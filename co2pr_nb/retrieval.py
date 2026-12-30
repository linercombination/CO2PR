"""FTS5 retrieval with explicit scope, bilingual term expansion, and deterministic reranking."""
from __future__ import annotations

import re
import sqlite3

from .textnorm import build_fts_query, count_matched_terms, expand_query, normalize


def _numeric_time_bonus(question: str, text: str) -> float:
    """Boost chunks that report a duration meeting/relating to the question's numeric time constraint."""
    qlow = normalize(question)
    time_re = r"\b(?:hours?|h|min(?:ute)?s?|days?|weeks?)\b"
    if not re.search(time_re, qlow):
        return 0.0
    low = normalize(text)
    threshold = re.search(r"(?:over|more than|at least|above|greater than|>|≥)\s*(\d+(?:\.\d+)?)\s*(?:hours?|h)\b", qlow)
    if threshold:
        need = float(threshold.group(1))
        durations = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*[-–]?\s*(?:hours?|h)\b", low)]
        if durations and max(durations) >= need:
            return 6.0
        return -2.0
    nums = re.findall(r"\b\d+(?:\.\d+)?\b", qlow)
    if not nums:
        return 0.0
    bonus = 0.0
    for n in nums[:3]:
        for m in re.finditer(r"(?<![\d.])" + re.escape(n) + r"(?![\d.])", low):
            window = low[max(0, m.start() - 80): m.end() + 80]
            if re.search(time_re, window):
                bonus += 2.5
                break
    return bonus

DECISIONS = ("core", "topic", "method", "background")


def resolve_scope(con: sqlite3.Connection, scope: str | None) -> dict:
    raw = (scope or "all").strip()
    if raw in ("all", "core", "topic", "method", "background"):
        return {"kind": raw, "label": {"all": "全部纳入文献"}.get(raw, raw)}
    if raw.startswith("source:") or raw.startswith("record:"):
        sid = raw.split(":", 1)[1].strip()
        row = con.execute("SELECT source_id, title FROM sources WHERE source_id=?", (sid,)).fetchone()
        if row is None:
            raise ValueError(f"unknown source: {sid}")
        return {"kind": "source", "source_id": row["source_id"], "label": row["title"]}
    row = con.execute("SELECT source_id, title FROM sources WHERE source_id=?", (raw,)).fetchone()
    if row is not None:
        return {"kind": "source", "source_id": row["source_id"], "label": row["title"]}
    raise ValueError("scope must be all/core/topic/method/background or source:<record_id>")


def search(
    con: sqlite3.Connection,
    question: str,
    scope: str = "all",
    limit: int = 8,
    per_source: int = 3,
    candidate_limit: int = 160,
) -> dict:
    scope_info = resolve_scope(con, scope)
    terms = expand_query(question)
    base = {"question": question, "scope": scope_info, "terms": terms, "matches": []}
    if not terms:
        base["reason"] = "no_search_terms"
        return base
    fts_query = build_fts_query(terms)
    base["fts_query"] = fts_query
    if not fts_query:
        base["reason"] = "no_search_terms"
        return base

    where = []
    params: list = [fts_query]
    if scope_info["kind"] == "all":
        where.append("s.decision NOT IN ('exclude', 'pending')")
    elif scope_info["kind"] == "source":
        where.append("s.source_id = ?")
        params.append(scope_info["source_id"])
    else:
        where.append("s.decision = ?")
        params.append(scope_info["kind"])
    sql = f"""
      SELECT c.id AS chunk_rowid, c.chunk_uid, c.text, c.page, c.char_start, c.char_end,
             c.sha256, c.source_id, c.parse_id, s.title, s.authors, s.year, s.venue, s.doi, s.decision,
             bm25(chunks_fts) AS bm25_score
      FROM chunks_fts
      JOIN chunks c ON c.id = chunks_fts.rowid
      JOIN artifacts a ON a.sha256 = c.sha256 AND a.current_parse_id = c.parse_id
      JOIN sources s ON s.source_id = c.source_id
      WHERE chunks_fts MATCH ? AND {' AND '.join(where)}
      ORDER BY bm25_score
      LIMIT ?
    """
    try:
        rows = con.execute(sql, (*params, candidate_limit)).fetchall()
    except sqlite3.OperationalError as exc:
        base["reason"] = "fts_query_error: " + str(exc)
        return base

    scored = []
    for row in rows:
        text = row["text"]
        matched = count_matched_terms(text, terms)
        coverage = len(matched)
        if coverage == 0:
            continue
        base_score = -float(row["bm25_score"])
        title_low = normalize(row["title"] or "")
        title_hits = sum(1 for t in terms if t[:5] and t[:5] in title_low)
        score = base_score + 2.5 * coverage + 0.8 * title_hits + _numeric_time_bonus(question, text)
        if len(text) < 120:
            score -= 1.0
        scored.append((score, row, matched))
    scored.sort(key=lambda x: (-x[0], x[1]["chunk_uid"]))

    matches = []
    per = {}
    seen = set()
    for score, row, matched in scored:
        sid = row["source_id"]
        if per.get(sid, 0) >= per_source:
            continue
        key = normalize(row["text"])[:160]
        if key in seen:
            continue
        seen.add(key)
        per[sid] = per.get(sid, 0) + 1
        matches.append(
            {
                "chunk_uid": row["chunk_uid"],
                "chunk_rowid": row["chunk_rowid"],
                "text": row["text"],
                "page": row["page"],
                "char_start": row["char_start"],
                "char_end": row["char_end"],
                "sha256": row["sha256"],
                "source_id": sid,
                "parse_id": row["parse_id"],
                "title": row["title"],
                "authors": row["authors"],
                "year": row["year"],
                "venue": row["venue"],
                "doi": row["doi"],
                "decision": row["decision"],
                "score": round(float(score), 4),
                "matched_terms": matched,
            }
        )
        if len(matches) >= limit:
            break
    base["matches"] = matches
    base["candidate_count"] = len(rows)
    if not matches:
        base["reason"] = "no_fts_match"
    return base
