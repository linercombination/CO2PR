"""Core tests for CO2PR Notebook: import, retrieval, evidence-bound answers, trace, verify, LLM fallback."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from co2pr_nb.db import connect, open_db
from co2pr_nb.ingest import add_pdf
from co2pr_nb.provenance import trace_session, verify_session
from co2pr_nb.qa import ask, get_session
from co2pr_nb.retrieval import search
from co2pr_nb.textnorm import build_fts_query, expand_query


def make_pdf(text: str) -> bytes:
    """Build a minimal one-page PDF with extractable text (Helvetica)."""
    safe = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 11 Tf 36 750 Td ({safe}) Tj ET".encode("latin-1", errors="replace")
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(self.td.name)
        self.db = self.root / "data" / "test.sqlite"
        self.pdf = self.root / "paper.pdf"
        self.pdf.write_bytes(
            make_pdf(
                "CO2 electrolysis stability test. Flooding in the membrane electrode assembly causes degradation "
                "after 100 hours. The catalyst sustains Faradaic efficiency over long operation. "
                "Salt precipitation and carbonate formation also limit durability."
            )
        )

    def tearDown(self):
        self.td.cleanup()

    def _add(self, title="Test Paper"):
        return add_pdf(self.db, self.pdf, title=title, authors="Doe, Jane", year=2026,
                       venue="Journal of Tests", doi="10.1000/test.1", decision="core")

    def test_alias_expansion_and_fts_query(self):
        terms = expand_query("MEA 制 CO 的稳定性受哪些因素影响？")
        for expected in ("mea", "membrane", "electrode", "assembly", "stability", "durability", "degradation"):
            self.assertIn(expected, terms)
        q = build_fts_query(["stability", "co2"])
        self.assertIn('"stability"', q)
        self.assertIn(" OR ", q)

    def test_add_parse_search_scope(self):
        result = self._add()
        self.assertEqual(result["status"], "added")
        self.assertIn("parse", result)
        self.assertEqual(result["parse"]["status"], "ok")
        con = connect(self.db)
        try:
            r = search(con, "What causes flooding degradation?", scope="all")
            self.assertTrue(r["matches"], "expected FTS hits")
            self.assertIn("flooding", r["terms"])
            self.assertTrue(any("flooding" in m["text"].lower() for m in r["matches"]))
            self.assertEqual(search(con, "flooding", scope="source:" + result["source_id"])["matches"][0]["source_id"], result["source_id"])
            with self.assertRaises(ValueError):
                search(con, "flooding", scope="bogus")
            # non-matching scope decision should not return core-only content
            r_topic = search(con, "flooding", scope="topic")
            self.assertEqual(r_topic["matches"], [])
        finally:
            con.close()

    def test_evidence_answer_citations_trace_verify(self):
        added = self._add()
        r = ask(self.db, "What causes flooding degradation in the membrane electrode assembly?")
        self.assertEqual(r["mode"], "evidence")
        self.assertEqual(r["status"], "evidence_only")
        self.assertTrue(r["claims"])
        self.assertTrue(r["citations"])
        self.assertIn("未调用语言模型", r["answer"])
        self.assertTrue(any("flooding" in c["quote"].lower() for c in r["citations"]))
        self.assertEqual(r["citations"][0]["source_id"], added["source_id"])
        self.assertTrue(r["citations"][0]["quote"])
        self.assertTrue(r["citations"][0]["pdf_url"].startswith("/pdf/"))
        trace = trace_session(self.db, r["session_id"])
        self.assertEqual(len(trace["citations"]), len(r["citations"]))
        chain = trace["citations"][0]["chain"]
        self.assertEqual(chain["sha256"], added["sha256"])
        self.assertTrue(chain["parse_id"].startswith("p_"))
        self.assertTrue(chain["source_uri"])
        ver = verify_session(self.db, r["session_id"])
        self.assertEqual(ver["checked"], len(r["citations"]))
        self.assertEqual(ver["failed"], 0, ver)
        self.assertGreaterEqual(ver["ok"], 1)
        # reload gives same persisted answer/citations
        con = connect(self.db)
        try:
            again = get_session(con, r["session_id"])
            self.assertEqual(again["answer"], r["answer"])
            self.assertEqual(len(again["citations"]), len(r["citations"]))
            self.assertTrue(again["retrieval"]["terms"])
        finally:
            con.close()

    def test_verify_detects_tampering(self):
        added = self._add()
        r = ask(self.db, "flooding degradation membrane")
        con = connect(self.db)
        try:
            uri = con.execute("SELECT storage_uri FROM artifacts WHERE sha256=?", (added["sha256"],)).fetchone()[0]
        finally:
            con.close()
        Path(uri).write_bytes(Path(uri).read_bytes() + b"\n%tamper\n")
        ver = verify_session(self.db, r["session_id"])
        self.assertEqual(ver["failed"], len(ver["results"]))
        self.assertTrue(any("sha256_mismatch" in x["issues"] for x in ver["results"]))

    def test_llm_claim_validation_and_fallback(self):
        self._add()
        captured = {}

        def fake_provider(messages):
            captured["messages"] = messages
            return {
                "claims": [
                    {"text": "洪泛会导致膜电极组件退化。", "evidence_ids": ["E1"]},
                    {"text": "没有证据的声明。", "evidence_ids": ["E99"]},
                ],
                "unsupported": ["未找到关于压力的直接证据。"],
            }

        r = ask(self.db, "MEA 中什么会导致退化？", mode="llm", provider=fake_provider)
        self.assertEqual(r["mode"], "llm")
        self.assertEqual(r["status"], "partial")
        self.assertEqual(len(r["claims"]), 1)
        self.assertIn("洪泛", r["answer"])
        self.assertIn("证据未覆盖", r["answer"])
        self.assertTrue(r["citations"])
        self.assertEqual(len(captured["messages"]), 2)

        def failing_provider(messages):
            raise RuntimeError("network_error")

        r2 = ask(self.db, "What causes flooding?", mode="llm", provider=failing_provider)
        self.assertEqual(r2["mode"], "evidence")
        self.assertEqual(r2["status"], "evidence_only")
        self.assertIn("回退", r2["note"])

    def test_no_match_abstains(self):
        self._add()
        r = ask(self.db, "quantum cryptography blockchain")
        self.assertEqual(r["status"], "insufficient_evidence")
        self.assertEqual(r["citations"], [])
        self.assertIn("没有检索到", r["answer"])

    def test_duplicate_add_and_source_detail(self):
        a = self._add()
        b = add_pdf(self.db, self.pdf, title="Different title", source_id="should-not-be-used")
        self.assertEqual(b["status"], "duplicate")
        self.assertEqual(b["source_id"], a["source_id"])


if __name__ == "__main__":
    unittest.main()
