"""PDF parsing with Poppler, versioned into pages and retrievable chunks."""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
from pathlib import Path

from .db import utcnow

PARSER = "poppler-pdftotext"
CONFIG = {
    "tool": "pdftotext",
    "args": ["-enc", "UTF-8"],
    "chunk_target": 900,
    "chunk_max": 1200,
    "low_text_chars": 80,
    "skip_references": True,
    "chunk_version": 2,
    "max_pages": 400,
    "max_bytes": 120 * 1024 * 1024,
}
CONFIG_HASH = hashlib.sha256(json.dumps(CONFIG, sort_keys=True).encode()).hexdigest()[:16]


class ParseError(ValueError):
    pass


def _find_exe(name: str) -> str:
    exe = shutil.which(name)
    if not exe:
        raise ParseError(f"missing Poppler executable: {name}")
    return exe


def parser_version() -> str:
    for exe_name in ("pdftotext", "pdfinfo"):
        try:
            exe = _find_exe(exe_name)
            proc = subprocess.run([exe, "-v"], capture_output=True, timeout=15)
            text = (proc.stdout + proc.stderr).decode("utf-8", errors="replace")
            match = re.search(r"version\s+([0-9][0-9A-Za-z.\-]*)", text)
            if match:
                return match.group(1)
        except (OSError, subprocess.SubprocessError, ParseError):
            continue
    return "unknown"


def parse_id_for(sha256: str, version: str) -> str:
    raw = f"{sha256}|{PARSER}|{version}|{CONFIG_HASH}"
    return "p_" + hashlib.sha256(raw.encode()).hexdigest()[:16]


LIGATURES = str.maketrans({"ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬀ": "ff", "ﬄ": "ffl", "ﬅ": "ft", "ﬆ": "st", "\u00ad": ""})


def clean_page_text(raw: str) -> str:
    """Normalize ligatures and join lower-case words hyphenated across lines."""
    text = raw.translate(LIGATURES)
    text = re.sub(r"(?<=[a-z])-\s*\n\s*(?=[a-z])", "", text)
    text = re.sub(r"[ \t]+\n", "\n", text)
    return text.strip()


def _count_text_chars(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def _pdf_info(path: Path) -> int:
    exe = _find_exe("pdfinfo")
    proc = subprocess.run([exe, str(path)], capture_output=True, timeout=30)
    if proc.returncode != 0:
        raise ParseError("pdfinfo failed")
    info = proc.stdout.decode("utf-8", errors="replace")
    if re.search(r"^Encrypted:\s+yes", info, re.M):
        raise ParseError("encrypted PDF")
    match = re.search(r"^Pages:\s+(\d+)", info, re.M)
    if not match:
        raise ParseError("page count not found")
    return int(match.group(1))


def extract_pdf(path: str | Path) -> dict:
    """Return page texts and quality flags. Text offsets are relative to stored page text."""
    path = Path(path)
    if not path.is_file():
        raise ParseError("file not found")
    size = path.stat().st_size
    if size == 0 or size > CONFIG["max_bytes"]:
        raise ParseError("empty or oversized PDF")
    with open(path, "rb") as f:
        head = f.read(5)
    if head != b"%PDF-":
        raise ParseError("not a PDF")
    page_count = _pdf_info(path)
    if not 0 < page_count <= CONFIG["max_pages"]:
        raise ParseError("page limit exceeded")
    exe = _find_exe("pdftotext")
    proc = subprocess.run(
        [exe, *CONFIG["args"], str(path), "-"],
        capture_output=True,
        timeout=90,
    )
    if proc.returncode != 0:
        raise ParseError("pdftotext failed")
    text = proc.stdout.decode("utf-8", errors="replace")
    parts = text.split("\f")
    if len(parts) == page_count + 1 and not parts[-1].strip():
        parts = parts[:-1]
    if len(parts) != page_count:
        # Some PDFs contain stray form-feed characters in text; fall back to exact per-page extraction.
        parts = []
        for number in range(1, page_count + 1):
            one = subprocess.run(
                [exe, *CONFIG["args"], "-f", str(number), "-l", str(number), str(path), "-"],
                capture_output=True,
                timeout=45,
            )
            if one.returncode != 0:
                raise ParseError("per-page pdftotext failed")
            parts.append(one.stdout.decode("utf-8", errors="replace"))
    pages: list[tuple[int, str]] = []
    low_text_pages: list[int] = []
    pages_with_text = 0
    for number, raw in enumerate(parts, 1):
        cleaned = clean_page_text(raw)
        pages.append((number, cleaned))
        if _count_text_chars(cleaned) >= CONFIG["low_text_chars"]:
            pages_with_text += 1
        else:
            low_text_pages.append(number)
    return {
        "page_count": page_count,
        "pages": pages,
        "pages_with_text": pages_with_text,
        "low_text_pages": low_text_pages,
    }


def _segments(text: str) -> list[tuple[int, int]]:
    segs: list[tuple[int, int]] = []
    start = 0
    for m in re.finditer(r"\n\s*\n+", text):
        seg = text[start:m.start()]
        if seg.strip():
            segs.append((start, m.start()))
        start = m.end()
    seg = text[start:]
    if seg.strip():
        segs.append((start, len(text)))
    return segs


def _split_long(text: str, start: int, end: int, limit: int) -> list[tuple[int, int]]:
    """Split [start,end) at line/sentence boundaries into pieces <= limit chars."""
    pieces: list[tuple[int, int]] = []
    cur = start
    while end - cur > limit:
        window = text[cur : cur + limit]
        cut = max(window.rfind("\n"), window.rfind(". "))
        if cut < limit // 3:
            cut = window.rfind(" ")
        if cut <= 0:
            cut = limit
        nxt = cur + cut + (1 if cut < len(window) and window[cut] in ". \n" else 0)
        if nxt <= cur:
            nxt = cur + limit
        pieces.append((cur, nxt))
        cur = nxt
    if cur < end:
        pieces.append((cur, end))
    return pieces


def _looks_like_reference(text: str) -> bool:
    if re.match(r"^\s*(references|bibliography|notes and references)\b", text, re.I):
        return True
    # Author-year references wrapped across lines: look for year, journal and author/volume patterns.
    years = len(re.findall(r"\b(19|20)\d{2}\b", text))
    journals = len(re.findall(
        r"\b(?:J\.|Chem\.|Sci\.|ACS|Nat\.|Adv\.|Angew\.|Energy|Mater\.|Commun\.|Lett\.|Electrochem|Catal\.|Soc\.|Rev\.|Phys\.|Appl\.|RSC|Wiley|Elsevier)",
        text,
    ))
    dois = len(re.findall(r"10\.\d{4,9}/", text))
    author_initials = len(re.findall(r"\b[A-Z][a-z]+,\s+[A-Z]\.\s*(?:[A-Z]\.\s*)?", text))
    volume_year = len(re.findall(r"\b(19|20)\d{2},\s*\d+", text))
    indexed_markers = len(re.findall(r"(?:\(\d{1,3}\)|\[\d{1,3}\]|^\s*\d{1,3}\.\s)", text, re.M))
    if indexed_markers >= 2 and years >= 1:
        return True
    if years >= 2 and journals >= 2:
        return True
    if author_initials >= 2 and years >= 1:
        return True
    if volume_year >= 2:
        return True
    if years >= 3 and (journals >= 1 or dois >= 1):
        return True
    return False


def chunk_page(page_text: str, page: int, sha256: str) -> list[dict]:
    """Group paragraphs into chunks of roughly chunk_target characters."""
    atoms: list[tuple[int, int]] = []
    for start, end in _segments(page_text):
        if end - start > CONFIG["chunk_max"]:
            atoms.extend(_split_long(page_text, start, end, CONFIG["chunk_target"]))
        else:
            atoms.append((start, end))
    if not atoms and page_text.strip():
        atoms = _split_long(page_text, 0, len(page_text), CONFIG["chunk_target"])

    chunks: list[dict] = []
    cur_start: int | None = None
    cur_end: int | None = None

    def emit(start: int, end: int) -> None:
        while start < end and page_text[start].isspace():
            start += 1
        while end > start and page_text[end - 1].isspace():
            end -= 1
        if end - start < 25:
            return
        if CONFIG.get("skip_references") and _looks_like_reference(page_text[start:end]):
            return
        chunks.append(
            {
                "chunk_uid": f"{sha256[:12]}:p{page}:{start}-{end}",
                "page": page,
                "char_start": start,
                "char_end": end,
                "text": page_text[start:end],
            }
        )

    for start, end in atoms:
        if cur_start is None:
            cur_start, cur_end = start, end
        elif end - cur_start <= CONFIG["chunk_target"]:
            cur_end = end
        else:
            emit(cur_start, cur_end)
            cur_start, cur_end = start, end
    if cur_start is not None and cur_end is not None:
        emit(cur_start, cur_end)
    return chunks


def record_parse_failure(con: sqlite3.Connection, sha256: str, error: str) -> str:
    version = parser_version()
    parse_id = parse_id_for(sha256, version)
    con.execute(
        """INSERT OR IGNORE INTO parse_versions(parse_id, sha256, parser, parser_version, config_hash,
               status, page_count, pages_with_text, low_text_pages, warnings, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (parse_id, sha256, PARSER, version, CONFIG_HASH, "failed", 0, 0, "[]",
         json.dumps([str(error)[:500]], ensure_ascii=False), utcnow()),
    )
    con.execute("UPDATE artifacts SET current_parse_id=? WHERE sha256=?", (parse_id, sha256))
    con.commit()
    return parse_id


def ensure_parsed(con: sqlite3.Connection, source_id: str, sha256: str, path: str | Path) -> dict:
    """Parse a PDF once per (sha, parser, version, config); reuse existing version."""
    version = parser_version()
    parse_id = parse_id_for(sha256, version)
    existing = con.execute("SELECT * FROM parse_versions WHERE parse_id=?", (parse_id,)).fetchone()
    if existing is not None and existing["status"] != "failed":
        con.execute("UPDATE artifacts SET current_parse_id=? WHERE sha256=?", (parse_id, sha256))
        con.commit()
        return {"parse_id": parse_id, "status": existing["status"], "reused": True,
                "page_count": existing["page_count"], "pages_with_text": existing["pages_with_text"],
                "low_text_pages": json.loads(existing["low_text_pages"] or "[]")}
    if existing is not None and existing["status"] == "failed":
        # Allow a previously failed parse to be retried after a parser fix.
        con.execute("DELETE FROM parse_versions WHERE parse_id=?", (parse_id,))
        con.commit()
    try:
        parsed = extract_pdf(path)
    except (ParseError, OSError, subprocess.SubprocessError) as exc:
        record_parse_failure(con, sha256, str(exc))
        return {"parse_id": parse_id, "status": "failed", "reused": False, "error": str(exc),
                "page_count": 0, "pages_with_text": 0, "low_text_pages": []}
    status = "ok" if parsed["pages_with_text"] == parsed["page_count"] else "partial"
    if parsed["pages_with_text"] == 0:
        status = "no_text"
    warnings: list[str] = []
    if parsed["low_text_pages"]:
        warnings.append("low_text_pages: " + ",".join(str(p) for p in parsed["low_text_pages"]))
    con.execute(
        """INSERT INTO parse_versions(parse_id, sha256, parser, parser_version, config_hash,
               status, page_count, pages_with_text, low_text_pages, warnings, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (parse_id, sha256, PARSER, version, CONFIG_HASH, status, parsed["page_count"],
         parsed["pages_with_text"], json.dumps(parsed["low_text_pages"]),
         json.dumps(warnings, ensure_ascii=False), utcnow()),
    )
    con.executemany(
        "INSERT INTO pages(parse_id, page, text) VALUES(?,?,?)",
        [(parse_id, page, text) for page, text in parsed["pages"]],
    )
    ordinal = 0
    for page, text in parsed["pages"]:
        for chunk in chunk_page(text, page, sha256):
            ordinal += 1
            con.execute(
                """INSERT INTO chunks(chunk_uid, parse_id, sha256, source_id, page,
                       char_start, char_end, ordinal, text) VALUES(?,?,?,?,?,?,?,?,?)""",
                (chunk["chunk_uid"], parse_id, sha256, source_id, chunk["page"],
                 chunk["char_start"], chunk["char_end"], ordinal, chunk["text"]),
            )
    con.execute("UPDATE artifacts SET current_parse_id=? WHERE sha256=?", (parse_id, sha256))
    con.commit()
    return {"parse_id": parse_id, "status": status, "reused": False,
            "page_count": parsed["page_count"], "pages_with_text": parsed["pages_with_text"],
            "low_text_pages": parsed["low_text_pages"], "chunks": ordinal}
