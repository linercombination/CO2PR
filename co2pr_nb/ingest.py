"""Ingest Zotero-mapped PDFs and local PDFs into a clean notebook database."""
from __future__ import annotations

import csv
import json
import re
import shutil
import sqlite3
from pathlib import Path

from .db import add_receipt, connect, open_db, sha256_file, utcnow
from .parse import ensure_parsed


def _read_csv(path: str | Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def _read_jsonl(path: str | Path) -> list[dict]:
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_zotero_metadata(zotero_db: str | Path, keys: list[str]) -> dict[str, dict]:
    """Read-only, immutable read of Zotero metadata. Never writes Zotero."""
    path = Path(zotero_db)
    if not path.exists():
        return {}
    uri = path.resolve().as_uri() + "?mode=ro&immutable=1"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    out: dict[str, dict] = {}
    try:
        for key in keys:
            row = con.execute(
                "SELECT i.itemID, it.typeName FROM items i JOIN itemTypes it ON it.itemTypeID=i.itemTypeID WHERE i.key=?",
                (key,),
            ).fetchone()
            if row is None:
                continue
            fields = {
                r["fieldName"]: r["value"]
                for r in con.execute(
                    "SELECT f.fieldName, v.value FROM itemData d JOIN fields f ON f.fieldID=d.fieldID "
                    "JOIN itemDataValues v ON v.valueID=d.valueID WHERE d.itemID=?",
                    (row["itemID"],),
                )
            }
            creators = []
            for c in con.execute(
                "SELECT c.firstName, c.lastName, c.fieldMode FROM itemCreators ic JOIN creators c ON c.creatorID=ic.creatorID "
                "WHERE ic.itemID=? ORDER BY ic.orderIndex",
                (row["itemID"],),
            ):
                name = (c["lastName"] or "").strip()
                if c["firstName"]:
                    name = (name + ", " + c["firstName"]).strip(", ")
                if name:
                    creators.append(name)
            tags = [
                r["name"]
                for r in con.execute(
                    "SELECT t.name FROM itemTags it JOIN tags t ON t.tagID=it.tagID WHERE it.itemID=?",
                    (row["itemID"],),
                )
            ]
            out[key] = {
                "fields": fields,
                "creators": creators,
                "tags": tags,
                "item_type": row["typeName"],
            }
    finally:
        con.close()
    return out


def _year_from(value: str) -> int | None:
    match = re.search(r"(19|20)\d{2}", value or "")
    return int(match.group(0)) if match else None


def upsert_source(con: sqlite3.Connection, meta: dict) -> None:
    now = utcnow()
    con.execute(
        """INSERT INTO sources(source_id, record_id, zotero_item_key, title, authors, year, venue, doi,
               abstract, url, item_type, decision, reason, reading_scope, tags, metadata_source,
               created_at, updated_at)
           VALUES(:source_id, :record_id, :zotero_item_key, :title, :authors, :year, :venue, :doi,
               :abstract, :url, :item_type, :decision, :reason, :reading_scope, :tags, :metadata_source,
               :created_at, :updated_at)
           ON CONFLICT(source_id) DO UPDATE SET
               record_id=excluded.record_id, zotero_item_key=excluded.zotero_item_key,
               title=excluded.title, authors=excluded.authors, year=excluded.year, venue=excluded.venue,
               doi=excluded.doi, abstract=excluded.abstract, url=excluded.url, item_type=excluded.item_type,
               decision=excluded.decision, reason=excluded.reason, reading_scope=excluded.reading_scope,
               tags=excluded.tags, metadata_source=excluded.metadata_source, updated_at=excluded.updated_at""",
        dict(meta, created_at=meta.get("created_at") or now, updated_at=now),
    )


def import_zotero(
    db_path: str | Path,
    mapping_csv: str | Path,
    screening_csv: str | Path | None = None,
    zotero_db: str | Path | None = None,
    results_jsonl: str | Path | None = None,
    limit: int | None = None,
    parse: bool = True,
    progress=None,
) -> dict:
    con = open_db(db_path)
    mapping = _read_csv(mapping_csv)
    if limit:
        mapping = mapping[:limit]
    screening = {r["record_id"]: r for r in _read_csv(screening_csv)} if screening_csv and Path(screening_csv).exists() else {}
    expected = {}
    if results_jsonl and Path(results_jsonl).exists():
        expected = {r.get("record_id"): r.get("pdf_sha256") for r in _read_jsonl(results_jsonl)}
    keys = [r.get("zotero_item_key", "") for r in mapping if r.get("zotero_item_key")]
    zot = load_zotero_metadata(zotero_db, keys) if zotero_db else {}
    report = {
        "mapping_rows": len(mapping),
        "imported": 0,
        "failed": 0,
        "sha_mismatch": 0,
        "missing_file": 0,
        "duplicate_sha": 0,
        "parse": {"ok": 0, "partial": 0, "no_text": 0, "failed": 0},
        "failures": [],
        "metadata": {"title": 0, "authors": 0, "year": 0, "venue": 0, "doi": 0, "abstract": 0},
        "decisions": {},
    }
    for index, row in enumerate(mapping, 1):
        record_id = (row.get("record_id") or "").strip()
        if not record_id:
            continue
        key = (row.get("zotero_item_key") or "").strip()
        z = zot.get(key, {})
        fields = z.get("fields", {})
        scr = screening.get(record_id, {})
        title = (fields.get("title") or row.get("title") or "").strip()
        doi = (fields.get("DOI") or row.get("doi") or "").strip().lower()
        year = _year_from(fields.get("date") or scr.get("year") or "")
        venue = (fields.get("publicationTitle") or "").strip()
        authors = "; ".join(z.get("creators", []) or [])
        abstract = (fields.get("abstractNote") or "").strip()
        url = (fields.get("url") or (f"https://doi.org/{doi}" if doi else "")).strip()
        decision = (row.get("decision") or scr.get("decision") or "unknown").strip()
        meta = {
            "source_id": record_id,
            "record_id": record_id,
            "zotero_item_key": key,
            "title": title or record_id,
            "authors": authors,
            "year": year,
            "venue": venue,
            "doi": doi,
            "abstract": abstract,
            "url": url,
            "item_type": z.get("item_type", ""),
            "decision": decision,
            "reason": (scr.get("reason") or "").strip(),
            "reading_scope": (scr.get("reading_scope") or "").strip(),
            "tags": json.dumps(z.get("tags", []), ensure_ascii=False),
            "metadata_source": "zotero+project_screening" if z else "project_mapping",
        }
        for k in report["metadata"]:
            if meta.get(k) not in (None, ""):
                report["metadata"][k] += 1
        report["decisions"][decision] = report["decisions"].get(decision, 0) + 1
        upsert_source(con, meta)
        con.commit()

        local_file = (row.get("zotero_local_file") or "").strip()
        if not local_file or not Path(local_file).is_file():
            report["missing_file"] += 1
            report["failures"].append({"record_id": record_id, "reason": "missing_file", "path": local_file})
            continue
        path = Path(local_file)
        try:
            sha = sha256_file(path)
        except OSError as exc:
            report["failed"] += 1
            report["failures"].append({"record_id": record_id, "reason": "hash_error", "detail": str(exc)})
            continue
        exp = expected.get(record_id)
        if exp and sha.lower() != str(exp).lower():
            report["sha_mismatch"] += 1
            report["failures"].append({"record_id": record_id, "reason": "sha_mismatch", "expected": exp, "actual": sha})
            continue
        existing = con.execute("SELECT source_id FROM artifacts WHERE sha256=?", (sha,)).fetchone()
        if existing is not None:
            if existing["source_id"] == record_id:
                con.execute("UPDATE artifacts SET storage_uri=?, filename=? WHERE sha256=?",
                            (str(path.resolve()), path.name, sha))
                con.commit()
                if parse:
                    cur = con.execute("SELECT current_parse_id FROM artifacts WHERE sha256=?", (sha,)).fetchone()
                    pv = None
                    if cur and cur["current_parse_id"]:
                        pv = con.execute("SELECT status FROM parse_versions WHERE parse_id=?", (cur["current_parse_id"],)).fetchone()
                    if pv is None or pv["status"] not in ("ok", "partial"):
                        result = ensure_parsed(con, record_id, sha, path)
                        status = result.get("status", "failed")
                        report["parse"][status] = report["parse"].get(status, 0) + 1
                        if status == "failed":
                            report["failures"].append({"record_id": record_id, "reason": "parse_failed", "detail": result.get("error", "")})
            else:
                report["duplicate_sha"] += 1
                report["failures"].append({"record_id": record_id, "reason": "duplicate_sha", "other_source": existing["source_id"]})
            con.commit()
            report["imported"] += 1
            continue
        now = utcnow()
        con.execute(
            """INSERT INTO artifacts(sha256, source_id, filename, role, size_bytes, storage_kind, storage_uri, current_parse_id, added_at)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (sha, record_id, path.name, "main", path.stat().st_size, "zotero_path", str(path.resolve()), None, now),
        )
        add_receipt(con, "source_import", record_id, {
            "sha256": sha, "storage_kind": "zotero_path", "source_uri": str(path.resolve()),
            "zotero_item_key": key, "zotero_attachment_key": row.get("zotero_attachment_key", ""),
            "expected_sha256": exp, "sha_verified": bool(exp),
        })
        con.commit()
        report["imported"] += 1
        if parse:
            result = ensure_parsed(con, record_id, sha, path)
            status = result.get("status", "failed")
            report["parse"][status] = report["parse"].get(status, 0) + 1
            if status == "failed":
                report["failures"].append({"record_id": record_id, "reason": "parse_failed", "detail": result.get("error", "")})
        if progress and index % 10 == 0:
            progress(index, len(mapping), report)
    con.commit()
    con.close()
    return report


def add_pdf(
    db_path: str | Path,
    pdf_path: str | Path,
    title: str | None = None,
    doi: str = "",
    authors: str = "",
    year: int | None = None,
    venue: str = "",
    decision: str = "upload",
    source_id: str | None = None,
    parse: bool = True,
) -> dict:
    """Add an arbitrary local PDF. Original is copied to <db_dir>/sources/<sha>.pdf; original is untouched."""
    src = Path(pdf_path)
    if not src.is_file():
        raise ValueError("PDF not found")
    con = open_db(db_path)
    sha = sha256_file(src)
    existing = con.execute("SELECT source_id FROM artifacts WHERE sha256=?", (sha,)).fetchone()
    if existing is not None:
        con.close()
        return {"status": "duplicate", "sha256": sha, "source_id": existing["source_id"]}
    store = Path(db_path).resolve().parent / "sources"
    store.mkdir(parents=True, exist_ok=True)
    dest = store / (sha + ".pdf")
    if not dest.exists():
        shutil.copyfile(src, dest)
    if sha256_file(dest) != sha:
        con.close()
        raise ValueError("copied PDF hash mismatch")
    sid = source_id or ("upload-" + sha[:12])
    now = utcnow()
    meta = {
        "source_id": sid,
        "record_id": None,
        "zotero_item_key": None,
        "title": (title or src.stem).strip() or src.stem,
        "authors": authors,
        "year": year,
        "venue": venue,
        "doi": doi.strip().lower(),
        "abstract": "",
        "url": "",
        "item_type": "journalArticle",
        "decision": decision,
        "reason": "local upload",
        "reading_scope": "",
        "tags": "[]",
        "metadata_source": "upload_form",
    }
    upsert_source(con, meta)
    con.execute(
        """INSERT INTO artifacts(sha256, source_id, filename, role, size_bytes, storage_kind, storage_uri, current_parse_id, added_at)
           VALUES(?,?,?,?,?,?,?,?,?)""",
        (sha, sid, src.name, "main", dest.stat().st_size, "file_path", str(dest), None, now),
    )
    add_receipt(con, "source_import", sid, {"sha256": sha, "storage_kind": "file_path", "source_uri": str(dest), "upload": True})
    con.commit()
    result = {"status": "added", "sha256": sha, "source_id": sid, "title": meta["title"]}
    if parse:
        parsed = ensure_parsed(con, sid, sha, dest)
        result["parse"] = parsed
    con.close()
    return result
