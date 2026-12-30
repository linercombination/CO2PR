"""Evidence-grounded Q&A: offline extractive by default, optional LLM synthesis with citation validation."""
from __future__ import annotations

import json
import random
import sqlite3
from datetime import datetime, timezone

from . import llm
from .db import add_receipt
from .retrieval import search
from .textnorm import best_excerpt

SYSTEM_PROMPT = """你是 CO₂ 电还原文献证据助手。只能使用用户消息中给出的 evidence 片段回答，绝不使用外部知识、常识补全或猜测。
用提问的语言回答。只输出一个 JSON 对象，形如：
{"claims":[{"text":"...","evidence_ids":["E1"]}],"unsupported":["..."]}
要求：
1. 每个 claim 必须至少引用一个给定 evidence 的 id，且只能引用给定的 id。
2. 每个 claim 只陈述证据直接支持的结论，不要外推单次实验到所有体系。
3. 没有直接证据时 claims 返回空数组，并在 unsupported 中说明缺少什么证据。
4. unsupported 列出当前证据无法回答的部分，可为空数组。"""


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _new_session_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    return f"s_{stamp}_{random.randrange(16**6):06x}"


def _build_evidence(matches: list[dict], terms: list[str], limit: int = 8) -> list[dict]:
    evidence = []
    for i, m in enumerate(matches[:limit], 1):
        _, _, quote = best_excerpt(m["text"], terms, target=460)
        if not quote or len(quote) < 30:
            quote = _collapse(m["text"])[:460]
        evidence.append(
            {
                "evidence_id": f"E{i}",
                "chunk_uid": m["chunk_uid"],
                "source_id": m["source_id"],
                "title": m["title"],
                "authors": m["authors"],
                "year": m["year"],
                "venue": m["venue"],
                "doi": m["doi"],
                "page": m["page"],
                "sha256": m["sha256"],
                "quote": quote,
                "score": m["score"],
                "matched_terms": m["matched_terms"],
            }
        )
    return evidence


def _persist(con: sqlite3.Connection, session_id: str, question: str, scope_label: str, mode: str,
             model: str, status: str, answer: str, claims: list[dict], matches: list[dict],
             retrieval: dict) -> None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.execute(
        "INSERT INTO sessions(session_id, question, scope, mode, model, status, answer, created_at) VALUES(?,?,?,?,?,?,?,?)",
        (session_id, question, scope_label, mode, model, status, answer, now),
    )
    for i, m in enumerate(matches, 1):
        con.execute(
            "INSERT OR IGNORE INTO retrieval_log(session_id, chunk_uid, rank, score, matched_terms) VALUES(?,?,?,?,?)",
            (session_id, m["chunk_uid"], i, m["score"], json.dumps(m["matched_terms"], ensure_ascii=False)),
        )
    citation_no = 0
    for ci, claim in enumerate(claims, 1):
        claim_id = f"c_{session_id}_{ci:02d}"
        con.execute(
            "INSERT INTO claims(claim_id, session_id, ordinal, text, verification) VALUES(?,?,?,?,?)",
            (claim_id, session_id, ci, claim["text"], claim.get("verification", "machine")),
        )
        for ev in claim["evidence"]:
            citation_no += 1
            citation_id = f"cit_{session_id}_{citation_no:02d}"
            con.execute(
                """INSERT INTO citations(citation_id, session_id, claim_id, chunk_uid, ordinal, quote, page, sha256, source_id, score)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (citation_id, session_id, claim_id, ev["chunk_uid"], citation_no, ev["quote"],
                 ev["page"], ev["sha256"], ev["source_id"], ev.get("score")),
            )
    add_receipt(con, "ask", session_id, {
        "question": question, "scope": scope_label, "mode": mode, "model": model, "status": status,
        "retrieval": {k: retrieval.get(k) for k in ("terms", "fts_query", "scope", "candidate_count", "reason")},
        "evidence": [e["chunk_uid"] for e in [ev for c in claims for ev in c["evidence"]]],
        "n_claims": len(claims),
    })
    con.commit()


def _citation_payload(citation_id: str, ev: dict) -> dict:
    return {
        "citation_id": citation_id,
        "evidence_id": ev["evidence_id"],
        "chunk_uid": ev["chunk_uid"],
        "quote": ev["quote"],
        "page": ev["page"],
        "sha256": ev["sha256"],
        "source_id": ev["source_id"],
        "title": ev["title"],
        "authors": ev["authors"],
        "year": ev["year"],
        "venue": ev["venue"],
        "doi": ev["doi"],
        "score": ev.get("score"),
        "pdf_url": f"/pdf/{ev['sha256']}#page={ev['page']}",
    }


def _response(session_id: str, question: str, scope_info: dict, mode: str, model: str, status: str,
              answer: str, claims_out: list[dict], retrieval: dict, note: str = "") -> dict:
    all_citations = []
    for claim in claims_out:
        for c in claim["citations"]:
            all_citations.append(c)
    return {
        "session_id": session_id,
        "question": question,
        "scope": scope_info,
        "mode": mode,
        "model": model,
        "status": status,
        "answer": answer,
        "claims": claims_out,
        "citations": all_citations,
        "retrieval": {k: retrieval.get(k) for k in ("terms", "fts_query", "scope", "candidate_count", "reason")},
        "note": note,
    }


def _evidence_mode(evidence: list[dict], limit: int = 5) -> tuple[list[dict], str, list[dict]]:
    chosen = evidence[:limit]
    claims = []
    for i, ev in enumerate(chosen, 1):
        claims.append({"text": _collapse(ev["quote"]), "evidence": [ev], "verification": "extracted"})
    out = []
    citation_no = 0
    lines = []
    for ci, claim in enumerate(claims, 1):
        citation_no += 1
        cid = f"cit_{citation_no:02d}"
        cpayload = _citation_payload(cid, claim["evidence"][0])
        out.append({
            "claim_id": f"c_{ci:02d}",
            "text": claim["text"],
            "verification": "extracted",
            "citations": [cpayload],
        })
        lines.append(f"[{citation_no}] {claim['text']}")
    answer = "未调用语言模型：以下为与问题最相关的原文摘录（直接引用，未改写）。\n\n" + "\n\n".join(lines)
    return out, answer, out


def _llm_claims(provider, question: str, scope_info: dict, evidence: list[dict]) -> tuple[list[dict], list[str]]:
    payload = {
        "question": question,
        "scope": scope_info.get("label", ""),
        "evidence": [
            {"id": e["evidence_id"], "title": e["title"], "year": e["year"], "venue": e["venue"],
             "doi": e["doi"], "page": e["page"], "excerpt": e["quote"]}
            for e in evidence
        ],
    }
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
    ]
    raw = provider(messages)
    if not isinstance(raw, dict):
        raise llm.LLMError("provider_returned_non_object")
    claims_raw = raw.get("claims", [])
    unsupported_raw = raw.get("unsupported", [])
    if not isinstance(claims_raw, list) or not isinstance(unsupported_raw, list):
        raise llm.LLMError("invalid_provider_shape")
    by_id = {e["evidence_id"]: e for e in evidence}
    claims = []
    for item in claims_raw[:8]:
        if not isinstance(item, dict):
            continue
        text = item.get("text")
        ids = item.get("evidence_ids")
        if not isinstance(text, str) or not text.strip() or len(text) > 900:
            continue
        if not isinstance(ids, list) or not ids:
            continue
        picked = []
        for eid in ids[:4]:
            if isinstance(eid, str) and eid in by_id and by_id[eid] not in picked:
                picked.append(by_id[eid])
        if not picked:
            continue
        claims.append({"text": _collapse(text), "evidence": picked, "verification": "machine"})
    unsupported = [str(x).strip()[:300] for x in unsupported_raw[:8] if str(x).strip()]
    return claims, unsupported


def _fallback_note(requested_mode: str, reason: str) -> str:
    return f"已请求 {requested_mode} 模式，但未能完成模型归纳（{reason}）；以下回退为证据摘录模式。"


def ask(db_path, question: str, scope: str = "all", mode: str = "auto", provider=None) -> dict:
    question = (question or "").strip()
    if not 1 <= len(question) <= 1000:
        raise ValueError("question must be 1..1000 characters")
    if mode not in ("auto", "evidence", "llm"):
        raise ValueError("mode must be auto/evidence/llm")
    from .db import open_db

    con = open_db(db_path)
    try:
        return _ask(con, question, scope, mode, provider)
    finally:
        con.close()


def _ask(con: sqlite3.Connection, question: str, scope: str, mode: str, provider) -> dict:
    session_id = _new_session_id()
    retrieval = search(con, question, scope=scope, limit=8, per_source=3)
    scope_info = retrieval["scope"]
    terms = retrieval["terms"]
    matches = retrieval["matches"]
    matches_payload = [
        {"chunk_uid": m["chunk_uid"], "score": m["score"], "matched_terms": m["matched_terms"]}
        for m in matches
    ]

    if not matches:
        answer = (
            "当前范围内没有检索到与该问题直接相关的原文片段。"
            "我校语料以英文论文为主，请尝试英文关键词、更具体的术语，或放宽检索范围。"
            "注意：未命中只表示当前索引与范围内没有找到，不等于原文献不存在该结论。"
        )
        _persist(con, session_id, question, scope_info["label"], "evidence", "", "insufficient_evidence",
                 answer, [], matches, retrieval)
        return _response(session_id, question, scope_info, "evidence", "", "insufficient_evidence",
                         answer, [], retrieval, note=f"识别到的检索词：{', '.join(terms) or '无'}")

    evidence = _build_evidence(matches, terms)
    requested_mode = mode
    use_llm = mode == "llm" or (mode == "auto" and (provider is not None or llm.is_configured()))
    model = llm.model_name() if use_llm else ""
    note = ""
    claims = None
    unsupported: list[str] = []

    if use_llm and (provider is not None or llm.is_configured()):
        try:
            provider_fn = provider or llm.complete_json
            claims, unsupported = _llm_claims(provider_fn, question, scope_info, evidence)
            if not claims:
                note = _fallback_note("llm", "模型未返回可验证的引用声明")
                use_llm = False
        except Exception as exc:  # provider/protocol failures must degrade honestly
            note = _fallback_note("llm", str(exc)[:120] or type(exc).__name__)
            use_llm = False
    elif mode == "llm" or (mode == "auto" and not use_llm):
        if mode == "llm":
            note = _fallback_note("llm", "DEEPSEEK_API_KEY 未配置")
        use_llm = False

    if use_llm and claims:
        claims_out = []
        citation_no = 0
        lines = []
        for ci, claim in enumerate(claims, 1):
            cps = []
            for ev in claim["evidence"]:
                citation_no += 1
                cid = f"cit_{citation_no:02d}"
                cps.append(_citation_payload(cid, ev))
            claims_out.append({
                "claim_id": f"c_{ci:02d}",
                "text": claim["text"],
                "verification": "machine",
                "citations": cps,
            })
            markers = "".join(f"[{citation_no - len(cps) + j + 1}]" for j in range(len(cps)))
            lines.append(f"{claim['text']} {markers}")
        answer = "\n\n".join(lines)
        if unsupported:
            answer += "\n\n证据未覆盖：" + "；".join(unsupported)
        mode_out = "llm"
        status = "partial" if unsupported else "answered"
        # Persist claims with actual evidence objects.
        persist_claims = [
            {"text": c["text"], "evidence": [ev for ev in claim["evidence"]],
             "verification": "machine"}
            for c, claim in zip(claims_out, claims)
        ]
        _persist(con, session_id, question, scope_info["label"], mode_out, model, status, answer,
                 persist_claims, matches, retrieval)
        return get_session(con, session_id, note=note)

    claims_out, answer, _ = _evidence_mode(evidence)
    # Re-key claim/citation ids with the real session id before persisting.
    persist_claims = []
    for claim in claims_out:
        persist_claims.append({"text": claim["text"], "evidence": [ev for ev in evidence if ev["evidence_id"] == claim["citations"][0]["evidence_id"]], "verification": "extracted"})
    _persist(con, session_id, question, scope_info["label"], "evidence", "", "evidence_only", answer,
             persist_claims, matches, retrieval)
    # Reload from DB so claim/citation ids match persisted rows.
    return get_session(con, session_id, note=note)


def get_session(con: sqlite3.Connection, session_id: str, note: str = "") -> dict:
    row = con.execute("SELECT * FROM sessions WHERE session_id=?", (session_id,)).fetchone()
    if row is None:
        raise ValueError("session not found")
    claims_rows = con.execute("SELECT * FROM claims WHERE session_id=? ORDER BY ordinal", (session_id,)).fetchall()
    claims_out = []
    all_citations = []
    for claim in claims_rows:
        crows = con.execute(
            """SELECT c.*, s.title, s.authors, s.year, s.venue, s.doi, s.decision
               FROM citations c JOIN sources s ON s.source_id = c.source_id
               WHERE c.claim_id=? ORDER BY c.ordinal""",
            (claim["claim_id"],),
        ).fetchall()
        cps = []
        for c in crows:
            cp = {
                "citation_id": c["citation_id"],
                "chunk_uid": c["chunk_uid"],
                "quote": c["quote"],
                "page": c["page"],
                "sha256": c["sha256"],
                "source_id": c["source_id"],
                "title": c["title"],
                "authors": c["authors"],
                "year": c["year"],
                "venue": c["venue"],
                "doi": c["doi"],
                "score": c["score"],
                "pdf_url": f"/pdf/{c['sha256']}#page={c['page']}",
            }
            cps.append(cp)
            all_citations.append(cp)
        claims_out.append({
            "claim_id": claim["claim_id"],
            "text": claim["text"],
            "verification": claim["verification"],
            "citations": cps,
        })
    # scope label: sessions.scope stores label; reconstruct a minimal scope object.
    scope_info = {"label": row["scope"]}
    retrieval = {
        "terms": [],
        "fts_query": "",
        "scope": row["scope"],
        "candidate_count": None,
        "reason": "",
    }
    receipt = con.execute("SELECT payload_json FROM receipts WHERE kind='ask' AND subject=?", (session_id,)).fetchone()
    if receipt is not None:
        try:
            payload = json.loads(receipt["payload_json"])
            saved = payload.get("retrieval") or {}
            retrieval.update({k: saved[k] for k in ("terms", "fts_query", "candidate_count", "reason") if k in saved})
            retrieval["scope"] = saved.get("scope", row["scope"])
        except Exception:
            pass
    return _response(session_id, row["question"], scope_info, row["mode"], row["model"], row["status"],
                     row["answer"], claims_out, retrieval, note=note)
