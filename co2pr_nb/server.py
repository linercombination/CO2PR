"""Local web workspace for CO2PR Notebook (stdlib only)."""
from __future__ import annotations

import json
import mimetypes
import re
import tempfile
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import __version__, llm
from .db import connect, open_db
from .ingest import add_pdf
from .provenance import trace_session, verify_session
from .qa import ask as qa_ask, get_session

WEB_ROOT = Path(__file__).resolve().parent / "web"
STATIC_INDEX = WEB_ROOT / "index.html"


def _json_bytes(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, default=str).encode("utf-8")


def _status_payload(db_path: str) -> dict:
    con = connect(db_path)
    try:
        def one(sql, params=()):
            return con.execute(sql, params).fetchone()[0]
        decisions = {
            r["decision"]: r["n"]
            for r in con.execute("SELECT decision, COUNT(*) AS n FROM sources GROUP BY decision ORDER BY decision")
        }
        parse_status = {
            r["status"]: r["n"]
            for r in con.execute(
                "SELECT COALESCE(pv.status, 'unparsed') AS status, COUNT(*) AS n "
                "FROM artifacts a LEFT JOIN parse_versions pv ON pv.parse_id=a.current_parse_id "
                "GROUP BY COALESCE(pv.status, 'unparsed')"
            )
        }
        return {
            "app": "CO2PR Notebook",
            "version": __version__,
            "sources": one("SELECT COUNT(*) FROM sources"),
            "artifacts": one("SELECT COUNT(*) FROM artifacts"),
            "decisions": decisions,
            "parse_status": parse_status,
            "pages": one("SELECT COUNT(*) FROM pages"),
            "chunks": one("SELECT COUNT(*) FROM chunks"),
            "sessions": one("SELECT COUNT(*) FROM sessions"),
            "metadata": {
                "doi": one("SELECT COUNT(*) FROM sources WHERE doi <> ''"),
                "authors": one("SELECT COUNT(*) FROM sources WHERE authors <> ''"),
                "abstract": one("SELECT COUNT(*) FROM sources WHERE abstract <> ''"),
            },
            "llm_configured": llm.is_configured(),
            "llm_model": llm.model_name() if llm.is_configured() else "",
        }
    finally:
        con.close()


def _sources_payload(db_path: str, q: str = "", decision: str = "", limit: int = 300) -> list[dict]:
    con = connect(db_path)
    try:
        sql = """
          SELECT s.source_id, s.record_id, s.zotero_item_key, s.title, s.authors, s.year, s.venue, s.doi,
                 s.item_type, s.decision, s.reason, s.reading_scope, s.tags, s.metadata_source,
                 s.url, length(s.abstract) AS abstract_chars,
                 a.sha256, a.filename, a.storage_kind, a.storage_uri, a.size_bytes,
                 pv.parse_id, pv.status AS parse_status, pv.page_count, pv.pages_with_text,
                 pv.low_text_pages, pv.parser, pv.parser_version,
                 (SELECT COUNT(*) FROM chunks c WHERE c.parse_id = a.current_parse_id) AS chunks
          FROM sources s
          LEFT JOIN artifacts a ON a.source_id = s.source_id
          LEFT JOIN parse_versions pv ON pv.parse_id = a.current_parse_id
          WHERE 1=1
        """
        params: list = []
        if decision:
            sql += " AND s.decision = ?"
            params.append(decision)
        if q:
            sql += " AND (s.title LIKE ? OR s.authors LIKE ? OR s.doi LIKE ? OR s.venue LIKE ? OR s.reason LIKE ?)"
            pat = f"%{q}%"
            params += [pat] * 5
        sql += " ORDER BY s.source_id LIMIT ?"
        params.append(limit)
        rows = con.execute(sql, params).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            try:
                d["tags"] = json.loads(d.get("tags") or "[]")
            except Exception:
                d["tags"] = []
            try:
                d["low_text_pages"] = json.loads(d.get("low_text_pages") or "[]")
            except Exception:
                d["low_text_pages"] = []
            d["pdf_url"] = f"/pdf/{d['sha256']}" if d.get("sha256") else None
            out.append(d)
        return out
    finally:
        con.close()


def _source_detail(db_path: str, source_id: str) -> dict:
    con = connect(db_path)
    try:
        r = con.execute(
            """SELECT s.*, a.sha256, a.filename, a.storage_kind, a.storage_uri, a.size_bytes,
                      pv.parse_id, pv.status AS parse_status, pv.page_count, pv.pages_with_text,
                      pv.low_text_pages, pv.warnings, pv.parser, pv.parser_version
               FROM sources s
               LEFT JOIN artifacts a ON a.source_id = s.source_id
               LEFT JOIN parse_versions pv ON pv.parse_id = a.current_parse_id
               WHERE s.source_id = ?""",
            (source_id,),
        ).fetchone()
        if r is None:
            raise ValueError("source not found")
        d = dict(r)
        for key in ("tags", "low_text_pages", "warnings"):
            try:
                d[key] = json.loads(d.get(key) or "[]")
            except Exception:
                d[key] = []
        d["pdf_url"] = f"/pdf/{d['sha256']}" if d.get("sha256") else None
        return d
    finally:
        con.close()


class Handler(BaseHTTPRequestHandler):
    server_version = "CO2PRNotebook/" + __version__
    db_path = str(Path("data") / "notebook.sqlite")

    def log_message(self, fmt, *args):
        return

    def _send(self, status: int, body: bytes, content_type: str = "application/json; charset=utf-8", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, status: int = 200):
        self._send(status, _json_bytes(obj))

    def _error(self, status: int, message: str):
        self._json({"error": message}, status)

    def do_GET(self):
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            if path in ("/", "/index.html"):
                body = STATIC_INDEX.read_bytes()
                self._send(200, body, "text/html; charset=utf-8")
                return
            if path == "/favicon.ico":
                self._send(204, b"", "image/x-icon")
                return
            if path == "/api/status":
                self._json(_status_payload(self.db_path))
                return
            if path == "/api/sources":
                q = (qs.get("q") or [""])[0]
                decision = (qs.get("decision") or [""])[0]
                self._json({"sources": _sources_payload(self.db_path, q=q, decision=decision)})
                return
            if path.startswith("/api/source/"):
                sid = path[len("/api/source/"):]
                self._json(_source_detail(self.db_path, sid))
                return
            if path.startswith("/api/session/"):
                sid = path[len("/api/session/"):]
                con = open_db(self.db_path)
                try:
                    self._json(get_session(con, sid))
                finally:
                    con.close()
                return
            if path.startswith("/api/trace/"):
                sid = path[len("/api/trace/"):]
                self._json(trace_session(self.db_path, sid))
                return
            if path.startswith("/api/verify/"):
                sid = path[len("/api/verify/"):]
                self._json(verify_session(self.db_path, sid))
                return
            if path.startswith("/pdf/"):
                sha = path[len("/pdf/"):]
                if not re.fullmatch(r"[a-f0-9]{64}", sha):
                    self._error(400, "invalid sha256")
                    return
                con = connect(self.db_path)
                try:
                    row = con.execute("SELECT storage_uri, filename FROM artifacts WHERE sha256=?", (sha,)).fetchone()
                finally:
                    con.close()
                if row is None:
                    self._error(404, "artifact not found")
                    return
                fpath = Path(row["storage_uri"])
                if not fpath.is_file():
                    self._error(404, "original file missing")
                    return
                self._serve_pdf(fpath, row["filename"])
                return
            self._error(404, "not found")
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception:
            traceback.print_exc()
            self._error(500, "internal error")

    def _serve_pdf(self, fpath: Path, filename: str):
        size = fpath.stat().st_size
        range_header = self.headers.get("Range")
        start, end = 0, size - 1
        status = 200
        if range_header:
            m = re.match(r"bytes=(\d*)-(\d*)$", range_header.strip())
            if m:
                if m.group(1):
                    start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
                if not m.group(1) and m.group(2):
                    start = max(0, size - int(m.group(2)))
                if start > end or start >= size:
                    self._send(416, b"", "application/pdf", {"Content-Range": f"bytes */{size}"})
                    return
                status = 206
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", "application/pdf")
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Disposition", "inline; filename*=UTF-8''" + __import__("urllib.parse").parse.quote(filename))
        if status == 206:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "private, max-age=300")
        self.end_headers()
        try:
            with open(fpath, "rb") as f:
                f.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = f.read(min(64 * 1024, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)
            length = int(self.headers.get("Content-Length", "0") or 0)
            if length > 60 * 1024 * 1024:
                self._error(413, "request too large")
                return
            body = self.rfile.read(length) if length else b""
            if path == "/api/ask":
                try:
                    payload = json.loads(body.decode("utf-8"))
                except Exception:
                    self._error(400, "invalid JSON body")
                    return
                question = (payload.get("question") or "").strip()
                scope = (payload.get("scope") or "all").strip()
                mode = (payload.get("mode") or "auto").strip()
                if not question:
                    self._error(400, "question is required")
                    return
                result = qa_ask(self.db_path, question, scope=scope, mode=mode)
                self._json(result)
                return
            if path == "/api/upload":
                if not body.startswith(b"%PDF-"):
                    self._error(400, "only PDF uploads are supported in this MVP")
                    return
                filename = (qs.get("filename") or ["upload.pdf"])[0]
                filename = re.sub(r"[^A-Za-z0-9._\- \u4e00-\u9fff]+", "_", filename)[:120] or "upload.pdf"
                title = (qs.get("title") or [""])[0].strip() or Path(filename).stem
                with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tf:
                    tf.write(body)
                    tmp = tf.name
                try:
                    result = add_pdf(self.db_path, tmp, title=title, decision="upload")
                    if result.get("status") == "added":
                        # use the uploaded filename as display filename
                        from .db import connect
                        con = connect(self.db_path)
                        try:
                            con.execute("UPDATE artifacts SET filename=? WHERE sha256=?", (filename, result["sha256"]))
                            con.commit()
                        finally:
                            con.close()
                    self._json(result)
                finally:
                    try:
                        Path(tmp).unlink()
                    except OSError:
                        pass
                return
            self._error(404, "not found")
        except ValueError as exc:
            self._error(400, str(exc))
        except Exception:
            traceback.print_exc()
            self._error(500, "internal error")


def run_server(db_path: str, host: str = "127.0.0.1", port: int = 8765):
    # initialize DB if needed
    con = open_db(db_path)
    con.close()
    Handler.db_path = str(Path(db_path).resolve())
    httpd = ThreadingHTTPServer((host, port), Handler)
    print(f"CO2PR Notebook: http://{host}:{port}  (db={Handler.db_path})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
