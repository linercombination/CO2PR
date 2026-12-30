"""Trace and verify citations back to original bytes and source metadata."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

from .db import connect, sha256_file
from .parse import CONFIG as PARSE_CONFIG, clean_page_text

_CACHE: dict = {}


def _extract_pages(path: Path) -> list[str]:
    key = str(path)
    if key in _CACHE:
        return _CACHE[key]
    exe = shutil.which("pdftotext")
    if not exe:
        raise RuntimeError("pdftotext not found")
    proc = subprocess.run([exe, *PARSE_CONFIG["args"], str(path), "-"], capture_output=True, timeout=90)
    if proc.returncode != 0:
        raise RuntimeError("pdftotext failed")
    text = proc.stdout.decode("utf-8", errors="replace")
    parts = text.split("\f")
    if parts and not parts[-1].strip():
        parts = parts[:-1]
    parts = [clean_page_text(p) for p in parts]
    _CACHE[key] = parts
    return parts


def _citation_chain(con, session_id: str | None = None) -> list[dict]:
    sql = """
      SELECT cit.citation_id, cit.session_id, cit.claim_id, cit.ordinal, cit.quote, cit.page,
             cit.sha256 AS cit_sha, cit.source_id, cit.score,
             c.chunk_uid, c.parse_id, c.page AS chunk_page, c.char_start, c.char_end,
             c.text AS chunk_text, c.sha256 AS chunk_sha,
             pv.parser, pv.parser_version, pv.config_hash, pv.status AS parse_status,
             pv.page_count, pv.low_text_pages, pv.warnings,
             a.storage_kind, a.storage_uri, a.filename, a.size_bytes,
             s.title, s.authors, s.year, s.venue, s.doi, s.record_id, s.zotero_item_key, s.decision
      FROM citations cit
      JOIN chunks c ON c.chunk_uid = cit.chunk_uid
      JOIN parse_versions pv ON pv.parse_id = c.parse_id
      JOIN artifacts a ON a.sha256 = c.sha256
      JOIN sources s ON s.source_id = cit.source_id
    """
    params: list = []
    if session_id:
        sql += " WHERE cit.session_id = ?"
        params.append(session_id)
    sql += " ORDER BY cit.session_id, cit.ordinal"
    rows = con.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def trace_session(db_path, session_id: str) -> dict:
    con = connect(db_path)
    try:
        session = con.execute("SELECT * FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if session is None:
            raise ValueError("session not found")
        rows = _citation_chain(con, session_id)
        claims = [dict(r) for r in con.execute("SELECT * FROM claims WHERE session_id=? ORDER BY ordinal", (session_id,))]
        citations = []
        for row in rows:
            citations.append({
                "citation_id": row["citation_id"],
                "claim_id": row["claim_id"],
                "page": row["page"],
                "quote": row["quote"],
                "chunk_uid": row["chunk_uid"],
                "chain": {
                    "parse_id": row["parse_id"],
                    "parser": row["parser"],
                    "parser_version": row["parser_version"],
                    "config_hash": row["config_hash"],
                    "parse_status": row["parse_status"],
                    "parse_page_count": row["page_count"],
                    "char_start": row["char_start"],
                    "char_end": row["char_end"],
                    "sha256": row["cit_sha"],
                    "storage_kind": row["storage_kind"],
                    "source_uri": row["storage_uri"],
                    "source_id": row["source_id"],
                    "record_id": row["record_id"],
                    "zotero_item_key": row["zotero_item_key"],
                    "doi": row["doi"],
                    "title": row["title"],
                    "year": row["year"],
                    "venue": row["venue"],
                },
            })
        return {
            "session": dict(session),
            "claims": claims,
            "citations": citations,
        }
    finally:
        con.close()


def verify_session(db_path, session_id: str | None = None, limit: int | None = None) -> dict:
    con = connect(db_path)
    results = []
    try:
        rows = _citation_chain(con, session_id)
        if limit is not None:
            rows = rows[:limit]
        for row in rows:
            issues: list[str] = []
            warnings: list[str] = []
            checks: dict = {}
            # 1) original bytes
            uri = row["storage_uri"]
            path = Path(uri) if uri else None
            if path is None or not path.is_file():
                issues.append("source_file_missing")
            else:
                checks["source_file"] = str(path)
                try:
                    actual = sha256_file(path)
                    checks["sha256"] = actual
                    if actual != row["cit_sha"] or actual != row["chunk_sha"]:
                        issues.append("sha256_mismatch")
                    else:
                        checks["sha256_verified"] = True
                except OSError as exc:
                    issues.append("sha256_read_error: " + str(exc))
            # 2) stored parse and chunk text
            try:
                page_row = con.execute(
                    "SELECT text FROM pages WHERE parse_id=? AND page=?", (row["parse_id"], row["chunk_page"])
                ).fetchone()
                if page_row is None:
                    issues.append("parse_page_missing")
                else:
                    page_text = page_row["text"]
                    slice_ok = page_text[row["char_start"]:row["char_end"]] == row["chunk_text"]
                    checks["stored_chunk_slice_ok"] = slice_ok
                    if not slice_ok:
                        issues.append("stored_chunk_slice_mismatch")
                    quote_in_chunk = row["quote"] in row["chunk_text"]
                    quote_in_page = row["quote"] in page_text
                    checks["quote_in_chunk"] = quote_in_chunk
                    checks["quote_in_page"] = quote_in_page
                    if not (quote_in_chunk and quote_in_page):
                        issues.append("quote_not_found_in_stored_text")
                    if row["page"] != row["chunk_page"]:
                        issues.append("page_mismatch")
            except Exception as exc:
                issues.append("stored_text_error: " + str(exc))
            # 3) low-text warning
            try:
                low_pages = json.loads(row["low_text_pages"] or "[]")
                if row["page"] in low_pages:
                    warnings.append("page_is_low_text")
            except Exception:
                pass
            # 4) re-extract from current original bytes and check the quoted page
            if path is not None and path.is_file() and "sha256_mismatch" not in issues:
                try:
                    pages = _extract_pages(path)
                    if row["page"] < 1 or row["page"] > len(pages):
                        issues.append("page_out_of_range_on_reextract")
                    else:
                        fresh = pages[row["page"] - 1]
                        fresh_quote = row["quote"] in fresh
                        checks["quote_in_fresh_extraction"] = fresh_quote
                        checks["fresh_page_chars"] = len(fresh)
                        if not fresh_quote:
                            issues.append("quote_not_found_in_reextracted_page")
                except Exception as exc:
                    warnings.append("reextract_failed: " + str(exc)[:160])
            results.append({
                "citation_id": row["citation_id"],
                "session_id": row["session_id"],
                "claim_id": row["claim_id"],
                "source_id": row["source_id"],
                "title": row["title"],
                "page": row["page"],
                "chunk_uid": row["chunk_uid"],
                "parse_id": row["parse_id"],
                "storage_uri": row["storage_uri"],
                "ok": not issues,
                "issues": issues,
                "warnings": warnings,
                "checks": checks,
            })
    finally:
        con.close()
    return {
        "session_id": session_id,
        "checked": len(results),
        "ok": sum(1 for r in results if r["ok"]),
        "failed": sum(1 for r in results if not r["ok"]),
        "results": results,
    }
