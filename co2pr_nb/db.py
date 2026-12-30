"""SQLite schema and small helpers for CO2PR Notebook."""
from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = "1"

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta(
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sources(
  source_id TEXT PRIMARY KEY,
  record_id TEXT,
  zotero_item_key TEXT,
  title TEXT NOT NULL,
  authors TEXT NOT NULL DEFAULT '',
  year INTEGER,
  venue TEXT NOT NULL DEFAULT '',
  doi TEXT NOT NULL DEFAULT '',
  abstract TEXT NOT NULL DEFAULT '',
  url TEXT NOT NULL DEFAULT '',
  item_type TEXT NOT NULL DEFAULT '',
  decision TEXT NOT NULL DEFAULT '',
  reason TEXT NOT NULL DEFAULT '',
  reading_scope TEXT NOT NULL DEFAULT '',
  tags TEXT NOT NULL DEFAULT '[]',
  metadata_source TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS artifacts(
  sha256 TEXT PRIMARY KEY,
  source_id TEXT NOT NULL REFERENCES sources(source_id) ON DELETE CASCADE,
  filename TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'main',
  size_bytes INTEGER NOT NULL,
  storage_kind TEXT NOT NULL,
  storage_uri TEXT NOT NULL,
  current_parse_id TEXT,
  added_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_artifacts_source ON artifacts(source_id);

CREATE TABLE IF NOT EXISTS parse_versions(
  parse_id TEXT PRIMARY KEY,
  sha256 TEXT NOT NULL REFERENCES artifacts(sha256) ON DELETE CASCADE,
  parser TEXT NOT NULL,
  parser_version TEXT NOT NULL,
  config_hash TEXT NOT NULL,
  status TEXT NOT NULL,
  page_count INTEGER NOT NULL,
  pages_with_text INTEGER NOT NULL,
  low_text_pages TEXT NOT NULL DEFAULT '[]',
  warnings TEXT NOT NULL DEFAULT '[]',
  created_at TEXT NOT NULL,
  UNIQUE(sha256, parser, parser_version, config_hash)
);

CREATE TABLE IF NOT EXISTS pages(
  parse_id TEXT NOT NULL REFERENCES parse_versions(parse_id) ON DELETE CASCADE,
  page INTEGER NOT NULL,
  text TEXT NOT NULL,
  PRIMARY KEY(parse_id, page)
);

CREATE TABLE IF NOT EXISTS chunks(
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  chunk_uid TEXT NOT NULL UNIQUE,
  parse_id TEXT NOT NULL REFERENCES parse_versions(parse_id) ON DELETE CASCADE,
  sha256 TEXT NOT NULL,
  source_id TEXT NOT NULL,
  page INTEGER NOT NULL,
  char_start INTEGER NOT NULL,
  char_end INTEGER NOT NULL,
  ordinal INTEGER NOT NULL,
  text TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_parse ON chunks(parse_id);
CREATE INDEX IF NOT EXISTS idx_chunks_source ON chunks(source_id);

CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
  text,
  content='chunks',
  content_rowid='id',
  tokenize='porter unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
  INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES('delete', old.id, old.text);
END;
CREATE TRIGGER IF NOT EXISTS chunks_au AFTER UPDATE ON chunks BEGIN
  INSERT INTO chunks_fts(chunks_fts, rowid, text) VALUES('delete', old.id, old.text);
  INSERT INTO chunks_fts(rowid, text) VALUES (new.id, new.text);
END;

CREATE TABLE IF NOT EXISTS sessions(
  session_id TEXT PRIMARY KEY,
  question TEXT NOT NULL,
  scope TEXT NOT NULL,
  mode TEXT NOT NULL,
  model TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL,
  answer TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS claims(
  claim_id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
  ordinal INTEGER NOT NULL,
  text TEXT NOT NULL,
  verification TEXT NOT NULL DEFAULT 'machine'
);

CREATE TABLE IF NOT EXISTS citations(
  citation_id TEXT PRIMARY KEY,
  session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
  claim_id TEXT,
  chunk_uid TEXT NOT NULL REFERENCES chunks(chunk_uid),
  ordinal INTEGER NOT NULL,
  quote TEXT NOT NULL,
  page INTEGER NOT NULL,
  sha256 TEXT NOT NULL,
  source_id TEXT NOT NULL,
  score REAL,
  UNIQUE(session_id, ordinal)
);

CREATE TABLE IF NOT EXISTS retrieval_log(
  session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
  chunk_uid TEXT NOT NULL,
  rank INTEGER NOT NULL,
  score REAL NOT NULL,
  matched_terms TEXT NOT NULL DEFAULT '[]',
  PRIMARY KEY(session_id, chunk_uid)
);

CREATE TABLE IF NOT EXISTS receipts(
  receipt_id TEXT PRIMARY KEY,
  kind TEXT NOT NULL,
  subject TEXT NOT NULL,
  payload_json TEXT NOT NULL,
  payload_sha256 TEXT NOT NULL,
  created_at TEXT NOT NULL
);
"""


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: str | Path, block: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            data = f.read(block)
            if not data:
                break
            h.update(data)
    return h.hexdigest()


def connect(db_path: str | Path) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=5000")
    return con


def init_db(con: sqlite3.Connection) -> None:
    con.executescript(SCHEMA)
    con.execute(
        "INSERT OR IGNORE INTO meta(key, value) VALUES('schema_version', ?)",
        (SCHEMA_VERSION,),
    )
    con.commit()


def open_db(db_path: str | Path) -> sqlite3.Connection:
    con = connect(db_path)
    init_db(con)
    return con


def add_receipt(con: sqlite3.Connection, kind: str, subject: str, payload: dict) -> str:
    payload_json = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
    receipt_id = "r_" + sha256_text(kind + "|" + subject + "|" + payload_json)[:16]
    con.execute(
        "INSERT OR REPLACE INTO receipts(receipt_id, kind, subject, payload_json, payload_sha256, created_at) VALUES(?,?,?,?,?,?)",
        (receipt_id, kind, subject, payload_json, sha256_text(payload_json), utcnow()),
    )
    return receipt_id
