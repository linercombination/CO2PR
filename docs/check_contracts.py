"""Check the published design examples without opening project data."""
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from decimal import Decimal
from copy import deepcopy

from pydantic import ValidationError
from contracts import ROOT, ROUTES, Ask, Session, Artifact, Annotation, generate, digest


def check():
    spec = json.loads((ROOT / "openapi.json").read_text("utf-8"))
    assert spec == generate()
    for ref in re.findall(r'"\$ref": "([^"]+)"', json.dumps(spec)):
        assert ref.split("/")[-1] in spec["components"]["schemas"]
    doc = (ROOT / "api-contract.md").read_text("utf-8")
    cases = json.loads(re.search(r"```json\n(.*?)\n```", doc, re.S)[1])
    responses = json.loads((ROOT / "api-responses.json").read_text("utf-8"))
    for method, path, body, result, _ in ROUTES:
        if result:
            result.model_validate(responses[path])
        assert f"{method} {path}" in doc, path
        if body:
            body.model_validate(cases[path])
    for action in ("compare", "score", "describe", "literature"):
        Ask.model_validate(cases[action])
    session = responses["/api/ask"]
    replay = responses["/api/session/{session_id}"]
    trace = responses["/api/trace/{session_id}"]
    assert all(session[key] == replay[key] for key in session if key not in ("reports", "provenance"))
    assert session["question"] == cases["literature"]["question"]
    assert replay["reports"] == trace["reports"] == [responses["/api/verify"]]
    assert replay["provenance"]["receipt_ids"] == trace["receipt_ids"]
    assert trace["snapshot_id"] == session["effective_scope"]["snapshot_id"]
    assert session["session_id"] == trace["session_id"] == cases["/api/verify"]["target_ref"]
    assert all(len(line.split("|")) == 6 for line in doc.splitlines() if line.startswith(("|GET ", "|POST ")))
    decision = cases["/api/review"]
    opinion = {k: v for k, v in decision.items() if k not in ("task_id", "interrupt_id", "state_version")}
    Annotation.model_validate(dict(opinion, operation="annotate"))
    broken = deepcopy(session)
    broken["citations"][0]["locator"].pop("unit_id")
    broken["provenance"]["content_hash"] = digest({k:v for k,v in broken.items() if k != "provenance"})
    assert session["citations"] == responses["/api/trace/{session_id}"]["anchors"]
    assert session["claims"][0]["claim_id"] == cases["/api/review"]["target_ref"]
    assert responses["/api/uploads"]["job_id"] == responses["/api/jobs/{job_id}"]["job_id"]
    view = responses["/api/artifacts/{artifact_id}"]
    assert view["data"] == cases["result"]
    assert view["provenance"]["spec_hash"] == digest(view["spec"])
    assert view["data_hash"] == cases["score"]["numeric"]["data_hash"]
    assert responses["/api/artifacts/{artifact_id}/recompute"]["revision"] == view["revision"] + 1
    for model, invalid in (
        (Session, dict(session, effective_scope=dict(session["effective_scope"], association_ids=[]))),
        (Session, dict(session, citations=[])),
        (Session, broken),
        (Annotation, dict(decision, operation="annotate")),
        (Session, dict(session, execution_state="waiting_review")),
        (Artifact, dict(view, data_hash="0"*64)),
    ):
        try:
            model.model_validate(invalid)
        except ValidationError:
            continue
        raise AssertionError("invalid response accepted")
    forecast = cases["/api/ask"]["numeric"]
    score = cases["score"]["numeric"]
    artifact = cases["result"]
    check_numeric(responses, cases, view)
    assert forecast["as_of_s"] + forecast["horizon_s"] == artifact[-1]["time_s"]
    assert artifact[-1]["value"] == artifact[-2]["value"] == "0.190"
    assert score["data_hash"] == digest(artifact) == cases["/api/artifacts/{artifact_id}/recompute"]["data_hash"]
    for bad in (dict(forecast, delay_s=-1), dict(score, revision=0), dict(score, data_hash="x")):
        try:
            Ask(question="test", numeric=bad)
        except ValidationError:
            continue
        raise AssertionError(bad)
    matrix = (ROOT / "review-matrix.md").read_text("utf-8")
    items = re.findall(r"^\|([ADRTENV]\d\d)\|", matrix, re.M)
    assert sorted(items) == sorted(f"{k}{i:02}" for k, n in zip("ADRTENV", (9,11,11,12,10,11,8))
                                   for i in range(1, n+1))
    diagram = ROOT / "architecture/diagrams"
    pages = ET.parse(diagram / "co2pr-architecture.drawio").getroot()
    assert len(pages) == len(list(diagram.glob("*.png"))) == 12
    check_graphs(pages, matrix)
    images = list(diagram.glob("*.png"))
    assert len({hashlib.sha256(p.read_bytes()).digest() for p in images}) == 12
    for page in pages:
        cells = list(page.iter("mxCell"))
        ids = {c.get("id") for c in cells}
        assert len(ids) == len(cells)
        assert all(c.get(k) in ids for c in cells for k in ("source", "target") if c.get(k))
    files = list(ROOT.rglob("*.md")) + [ROOT.parent / p for p in ("README.md","AGENTS.md","data/README.md","artifacts/README.md")]
    for file in files:
        for link in re.findall(r"\]\(([^)]+)\)", file.read_text("utf-8")):
            if "://" not in link:
                assert (file.parent / link.split("#")[0]).exists(), (file, link)
    print(f"{len(files)} documents, {len(items)} review criteria, {len(ROUTES)} routes, {len(pages)} diagrams OK")


def check_numeric(responses, cases, view):
    q2 = Session.model_validate(responses["forecast_session"])
    q3 = Session.model_validate(responses["score_session"])
    table = Artifact.model_validate(responses["score_table"])
    assert q2.numeric == cases["/api/ask"]["numeric"] and q3.numeric == cases["score"]["numeric"]
    assert q2.artifacts[0].model_dump() == {k: view[k] for k in ("artifact_id", "revision", "data_hash")}
    assert q3.artifacts[0].data_hash == table.data_hash
    assert view["provenance"]["input_hash"] == digest(view["data"][:-1])
    assert view["provenance"]["task_hash"] == digest(q2.numeric)
    assert view["provenance"]["forecast"]["session_id"] == q2.session_id
    obs = responses["/api/runs/{run_id}/series/{series_id}/observations"]["items"]
    for point, sample in zip(view["data"][:-1], obs, strict=True):
        assert sample["known_s"] <= q2.numeric["as_of_s"] and all(sample[k] == v for k, v in point.items())
    row = table.data[0]
    assert row["target_s"] == view["data"][-1]["time_s"] == view["provenance"]["forecast"]["target_s"]
    assert row["forecast"] == view["data"][-1]["value"] and row["n"] == 1
    assert abs(Decimal(row["forecast"]) - Decimal(row["actual"])) == Decimal(row["MAE"]) == Decimal(row["RMSE"])
    for key in ("series_id", "run_id"):
        assert row[key] == q2.numeric["series"][0][key]
    assert table.provenance.input_hash == digest([q2.artifacts[0].model_dump(), row["actual"]])
    assert table.provenance.task_hash == digest(q3.numeric)


def check_graphs(pages, matrix):
    files = "overall functions interaction literature-evidence runtime tools numeric provenance evaluation data artifacts rag".split()
    expected = "AB BC BD CE CF EG GH HI FJ JK IL KM LN MN DN NO OP QP".split()
    labels = "Open Notebook 工作台|FastAPI|LangGraph 编排与预算控制|原件读取与人工复核|文献证据服务|实验与时序服务|混合检索与重排|实验条件匹配|证据充分性与冲突判断|截止时刻可见数据|预测与条件比较|受约束回答生成|确定性结果与图表|出处链与回执|冻结候选结果|独立评测器|封存真值".split("|")
    maps = []
    for index, page in enumerate(pages):
        nodes = {c.get("id"): c.get("value") for c in page.iter("mxCell") if c.get("vertex") and len(c.get("id")) == 1}
        edges = [c.get("source") + c.get("target") for c in page.iter("mxCell") if c.get("edge")]
        assert set(nodes) == set("".join(edges)), files[index]
        if index == 0:
            assert sorted(edges) == sorted(expected)
            assert [nodes[chr(65+i)] for i in range(17)] == labels
        maps.append(set(nodes.values()))
    for row in matrix.splitlines():
        if not re.match(r"^\|[ADRTENV]\d\d\|", row):
            continue
        _, item, doc, graph, test, _ = row.split("|")
        assert doc and test
        if item in {"A06", "A07", "A08", "A09", "V08"}:
            assert graph == "治理条款"
            continue
        match = re.fullmatch(r"\[(\d+) · (.+)\]\(architecture/diagrams/(.+)\.png\)", graph)
        assert match, item
        number, node, file = match.groups()
        assert files[int(number)-1] == file and node in maps[int(number)-1], item


if __name__ == "__main__":
    check()
