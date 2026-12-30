"""Command line entry for CO2PR Notebook."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, llm
from .db import add_receipt, connect, open_db, utcnow
from .ingest import add_pdf, import_zotero
from .provenance import trace_session, verify_session
from .qa import ask as qa_ask, get_session
from .retrieval import search, resolve_scope

DEFAULT_DB = str(Path("data") / "notebook.sqlite")


def _db(args) -> str:
    return args.db or DEFAULT_DB


def cmd_init(args) -> int:
    con = open_db(_db(args))
    con.execute("INSERT OR REPLACE INTO meta(key, value) VALUES('created_at', ?)", (utcnow(),))
    con.commit()
    print(json.dumps({"status": "initialized", "db": str(Path(_db(args)).resolve())}, ensure_ascii=False))
    con.close()
    return 0


def cmd_import_zotero(args) -> int:
    def progress(i, total, report):
        print(f"[{i}/{total}] imported={report['imported']} failed={report['failed']} "
              f"parse={report['parse']}", file=sys.stderr, flush=True)

    report = import_zotero(
        _db(args), args.mapping, args.screening, args.zotero_db, args.results,
        limit=args.limit, parse=not args.no_parse, progress=progress,
    )
    if args.report:
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_add(args) -> int:
    result = add_pdf(
        _db(args), args.file, title=args.title, doi=args.doi or "", authors=args.authors or "",
        year=args.year, venue=args.venue or "", decision=args.decision or "upload",
        source_id=args.source_id, parse=not args.no_parse,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("status") in ("added", "duplicate") else 1


def cmd_status(args) -> int:
    con = connect(_db(args))
    def one(sql, params=()):
        return con.execute(sql, params).fetchone()[0]
    decisions = {
        r["decision"]: r["n"]
        for r in con.execute("SELECT decision, COUNT(*) AS n FROM sources GROUP BY decision ORDER BY decision")
    }
    parse_status = {
        r["status"]: r["n"]
        for r in con.execute("SELECT COALESCE(pv.status, 'unparsed') AS status, COUNT(*) AS n "
                             "FROM artifacts a LEFT JOIN parse_versions pv ON pv.parse_id=a.current_parse_id "
                             "GROUP BY COALESCE(pv.status, 'unparsed')")
    }
    out = {
        "db": str(Path(_db(args)).resolve()),
        "sources": one("SELECT COUNT(*) FROM sources"),
        "artifacts": one("SELECT COUNT(*) FROM artifacts"),
        "decisions": decisions,
        "parse_status": parse_status,
        "pages": one("SELECT COUNT(*) FROM pages"),
        "chunks": one("SELECT COUNT(*) FROM chunks"),
        "sessions": one("SELECT COUNT(*) FROM sessions"),
        "citations": one("SELECT COUNT(*) FROM citations"),
        "metadata": {
            "doi": one("SELECT COUNT(*) FROM sources WHERE doi <> ''"),
            "authors": one("SELECT COUNT(*) FROM sources WHERE authors <> ''"),
            "abstract": one("SELECT COUNT(*) FROM sources WHERE abstract <> ''"),
        },
        "llm_configured": llm.is_configured(),
        "llm_model": llm.model_name() if llm.is_configured() else "",
    }
    con.close()
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def cmd_list(args) -> int:
    con = connect(_db(args))
    sql = """SELECT s.source_id, s.title, s.authors, s.year, s.venue, s.doi, s.decision,
                    COUNT(c.id) AS chunks, pv.status AS parse_status, pv.page_count, pv.low_text_pages
             FROM sources s
             LEFT JOIN artifacts a ON a.source_id=s.source_id
             LEFT JOIN parse_versions pv ON pv.parse_id=a.current_parse_id
             LEFT JOIN chunks c ON c.parse_id=pv.parse_id
             WHERE 1=1"""
    params = []
    if args.decision:
        sql += " AND s.decision=?"
        params.append(args.decision)
    if args.search:
        sql += " AND (s.title LIKE ? OR s.authors LIKE ? OR s.doi LIKE ?)"
        pat = f"%{args.search}%"
        params += [pat, pat, pat]
    sql += " GROUP BY s.source_id ORDER BY s.source_id LIMIT ?"
    params.append(args.limit)
    rows = con.execute(sql, params).fetchall()
    if args.json:
        print(json.dumps([dict(r) for r in rows], ensure_ascii=False, indent=2))
    else:
        for r in rows:
            doi = r["doi"] or "DOI-未记录"
            print(f"{r['source_id']}  [{r['decision']}]  {r['year'] or '----'}  {r['title'][:90]}")
            print(f"    {r['venue'][:60]} | {doi} | chunks={r['chunks']} parse={r['parse_status']} pages={r['page_count']}")
    con.close()
    return 0


def cmd_ask(args) -> int:
    result = qa_ask(_db(args), args.question, scope=args.scope, mode=args.mode)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"\n[{result['mode']}] {result['status']}  session={result['session_id']}")
        print(result["answer"])
        if result.get("note"):
            print("\n注：" + result["note"])
        print("\n引用：")
        for i, c in enumerate(result["citations"], 1):
            print(f"[{i}] {c['title']} ({c['year']}) p.{c['page']}  doi={c['doi'] or 'UNKNOWN'}")
            print(f"    {c['quote'][:220]}")
    return 0


def cmd_trace(args) -> int:
    result = trace_session(_db(args), args.session)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        s = result["session"]
        print(f"session {s['session_id']} | {s['mode']} | {s['status']}")
        print(f"Q: {s['question']}")
        for cit in result["citations"]:
            ch = cit["chain"]
            print(f"\n[{cit['citation_id']}] claim={cit['claim_id']} p.{cit['page']}  {cit['quote'][:160]}")
            print(f"  chunk={cit['chunk_uid']}  parse={ch['parse_id']} ({ch['parser']} {ch['parser_version']}, {ch['parse_status']})")
            print(f"  sha256={ch['sha256']}  file={ch['source_uri']}")
            print(f"  source={ch['source_id']} / {ch['record_id']} / zotero={ch['zotero_item_key']} / doi={ch['doi'] or 'UNKNOWN'}")
    return 0


def cmd_verify(args) -> int:
    result = verify_session(_db(args), args.session, limit=args.limit)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"checked={result['checked']} ok={result['ok']} failed={result['failed']}")
        for r in result["results"]:
            mark = "OK" if r["ok"] else "FAIL"
            print(f"[{mark}] {r['citation_id']} {r['source_id']} p.{r['page']} "
                  f"issues={r['issues']} warnings={r['warnings']}")
    return 1 if result["failed"] else 0


def cmd_serve(args) -> int:
    from .server import run_server
    run_server(_db(args), host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="co2pr_nb", description="CO2PR Notebook — 本地文献证据问答")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_db(sp):
        sp.add_argument("--db", default=None, help=f"SQLite path (default {DEFAULT_DB})")

    sp = sub.add_parser("init", help="initialize database")
    add_db(sp); sp.set_defaults(func=cmd_init)

    sp = sub.add_parser("import-zotero", help="import verified Zotero-mapped PDFs")
    add_db(sp)
    sp.add_argument("--mapping", required=True)
    sp.add_argument("--screening", default=None)
    sp.add_argument("--zotero-db", default=None)
    sp.add_argument("--results", default=None)
    sp.add_argument("--limit", type=int, default=None)
    sp.add_argument("--no-parse", action="store_true")
    sp.add_argument("--report", default=None)
    sp.set_defaults(func=cmd_import_zotero)

    sp = sub.add_parser("add", help="add one local PDF as a source")
    add_db(sp)
    sp.add_argument("file")
    sp.add_argument("--title", default=None)
    sp.add_argument("--doi", default="")
    sp.add_argument("--authors", default="")
    sp.add_argument("--year", type=int, default=None)
    sp.add_argument("--venue", default="")
    sp.add_argument("--decision", default="upload")
    sp.add_argument("--source-id", default=None)
    sp.add_argument("--no-parse", action="store_true")
    sp.set_defaults(func=cmd_add)

    sp = sub.add_parser("status", help="database status and metadata coverage")
    add_db(sp); sp.set_defaults(func=cmd_status)

    sp = sub.add_parser("list", help="list sources")
    add_db(sp)
    sp.add_argument("--decision", default=None)
    sp.add_argument("--search", default=None)
    sp.add_argument("--limit", type=int, default=300)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_list)

    sp = sub.add_parser("ask", help="ask a question over the indexed notes")
    add_db(sp)
    sp.add_argument("question")
    sp.add_argument("--scope", default="all", help="all/core/topic/method/background or source:<id>")
    sp.add_argument("--mode", choices=["auto", "evidence", "llm"], default="auto")
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_ask)

    sp = sub.add_parser("trace", help="show citation chain for a session")
    add_db(sp); sp.add_argument("--session", required=True); sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_trace)

    sp = sub.add_parser("verify", help="verify citations against original bytes and re-extraction")
    add_db(sp); sp.add_argument("--session", default=None); sp.add_argument("--limit", type=int, default=None)
    sp.add_argument("--json", action="store_true")
    sp.set_defaults(func=cmd_verify)

    sp = sub.add_parser("serve", help="run local web workspace")
    add_db(sp); sp.add_argument("--host", default="127.0.0.1"); sp.add_argument("--port", type=int, default=8765)
    sp.set_defaults(func=cmd_serve)
    return p


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.func(args))
    except ValueError as exc:
        print(json.dumps({"status": "error", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
