"""Design contracts only. Generate with python docs/contracts.py (Pydantic 2)."""
import hashlib
import json
import re
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).parent
ID = Annotated[str, Field(min_length=1)]
SHA = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]
Seconds = Annotated[int, Field(ge=0)]
Positive = Annotated[int, Field(gt=0)]


def digest(value):
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Filters(Model):
    roles: list[Literal["main", "si", "source_data", "figure"]] = []
    years: list[int] = []
    venues: list[str] = []
    sections: list[str] = []
    allow_ocr: bool = True


class Series(Model):
    run_id: ID
    series_id: ID


class Frozen(Model):
    artifact_id: ID
    revision: Positive
    data_hash: SHA


class Timing(Model):
    as_of_s: Seconds
    delay_s: Seconds
    task_version: ID


class Forecast(Timing):
    task_version: Literal["point-v1", "window-v1"]

    @model_validator(mode="after")
    def target_grid(self):
        if self.horizon_s % 600 or self.as_of_s % 600:
            raise ValueError("off-grid instant")
        if self.task_version == "window-v1" and self.horizon_s < 1800:
            raise ValueError("window includes history")
        return self

    action: Literal["forecast"]
    series: list[Series] = Field(min_length=1, max_length=1)
    horizon_s: Positive
    model: ID


class Describe(Timing):
    task_version: Literal["retention-v1"]
    action: Literal["describe"]
    series: list[Series] = Field(min_length=1, max_length=1)


class Window(Model):
    start: Seconds
    end: Positive

    @model_validator(mode="after")
    def ordered(self):
        if self.start >= self.end:
            raise ValueError("empty window")
        return self


class Compare(Timing):
    task_version: Literal["compare-v1"]
    action: Literal["compare"]
    series: list[Series] = Field(min_length=2)
    window_s: Window
    condition_fields: list[ID]
    artifacts: list[Frozen] = []

    @model_validator(mode="after")
    def validate_window(self):
        if self.window_s.end > self.as_of_s or len({(s.run_id, s.series_id) for s in self.series}) < 2:
            raise ValueError("need distinct series and a visible window")
        return self


class Score(Frozen):
    action: Literal["score"]
    protocol_id: ID
    metrics: list[Literal["MAE", "RMSE", "MAPE", "sMAPE", "pinball", "coverage"]] = Field(min_length=1)


class Ask(Model):
    question: str = Field(min_length=1, max_length=1000)
    scope: str = Field(default="all", pattern="^(all|core|topic|method|background|source:[^ ]+)$")
    source_ids: list[ID] | None = None
    filters: Filters = Filters()
    mode: Literal["evidence", "auto", "llm"] = "evidence"
    allow_external: bool = False
    numeric: Annotated[Forecast | Describe | Compare | Score, Field(discriminator="action")] | None = None


class Target(Model):
    target_type: Literal["association", "parse", "citation", "claim", "artifact", "run", "observation", "session"]
    target_ref: ID
    expected_version: Positive
    data_hash: SHA | None = None

    @model_validator(mode="after")
    def require_hash(self):
        if self.target_type == "artifact" and not self.data_hash:
            raise ValueError("artifact hash required")
        return self


class Opinion(Target):
    request_id: ID
    verdict: Literal["human_verified", "disputed", "rejected"]
    reason: ID
    form_json: dict | None = None


class Review(Opinion):
    operation: Literal["resolve"]
    task_id: ID
    interrupt_id: ID
    state_version: Positive


class Annotation(Opinion):
    operation: Literal["annotate"]


class Recompute(Model):
    expected_revision: Positive
    data_hash: SHA
    params: Forecast | Compare | Describe


class Upload(Model):
    file: Annotated[str, Field(json_schema_extra={"format": "binary"})]
    role: Literal["main", "si", "source_data", "figure"]
    source_id: ID


class Scope(Model):
    snapshot_id: ID
    association_ids: list[ID]
    source_ids: list[ID]
    excluded: list[str]


class Locator(Model):
    type: Literal["unit", "page", "table_cell", "image", "sheet"]
    page: Positive | None = None
    unit_id: ID | None = None
    table: ID | None = None
    row: Positive | None = None
    column: Positive | None = None
    region: list[Seconds] | None = Field(default=None, min_length=4, max_length=4)
    figure: ID | None = None
    start: Seconds
    end: Positive

    @model_validator(mode="after")
    def anchors(self):
        required = {"page": ["page"], "unit": ["page", "unit_id"],
                    "table_cell": ["page", "unit_id", "table", "row", "column"],
                    "sheet": ["table", "row", "column"], "image": ["region", "figure"]}
        if self.start >= self.end or any(getattr(self, k) is None for k in required[self.type]):
            raise ValueError("incomplete locator")
        return self


class Citation(Model):
    citation_id: ID
    evidence_id: ID
    association_id: ID
    parse_id: ID
    sha256: SHA
    locator: Locator
    quote_sha256: SHA
    source_id: ID
    role: Literal["main", "si", "source_data", "figure"]
    title: ID
    quote: ID
    group_id: ID
    relation: Literal["support", "limit", "counter"]


    @model_validator(mode="after")
    def verify_quote(self):
        loc = self.locator
        if len(self.quote) != loc.end - loc.start or self.quote_sha256 != hashlib.sha256(self.quote.encode()).hexdigest():
            raise ValueError("invalid quote")
        anchor = {"unit": loc.unit_id, "page": loc.page,
                  "table_cell": [loc.unit_id, loc.table, loc.row, loc.column],
                  "sheet": [loc.table, loc.row, loc.column], "image": [loc.figure, loc.region]}[loc.type]
        key = ["span", 1, self.parse_id, loc.type, anchor, loc.start, loc.end, self.quote_sha256]
        if self.evidence_id != "ev_" + digest(key):
            raise ValueError("invalid evidence identity")
        return self


class Claim(Model):
    claim_id: ID
    text: ID
    citation_ids: list[ID] = Field(min_length=1)


class Pending(Model):
    task_id: ID
    interrupt_id: ID
    state_version: Positive
    target: Target
    deadline: ID


class Audit(Model):
    snapshot_id: ID
    receipt_ids: list[ID] = Field(min_length=1)
    content_hash: SHA


class Session(Model):
    numeric: dict | None = None
    requested_mode: Literal["evidence", "auto", "llm", "numeric"]
    requested_model: str | None
    effective_model: str | None
    external_calls: Seconds
    degradation: list[ID]
    provenance: Audit
    reports: list["Report"]
    review_history: list["Decision"]
    session_id: ID
    execution_state: Literal["queued", "running", "waiting_review", "succeeded", "failed", "expired", "cancelled"]
    answer_status: Literal["answered", "partial", "evidence_only", "insufficient_evidence", "insufficient_data"] | None
    review_state: Literal["unreviewed", "pending", "human_verified", "disputed", "rejected"]
    question: ID
    effective_scope: Scope
    mode: Literal["evidence", "llm", "numeric"]
    answer: str
    claims: list[Claim]
    citations: list[Citation]
    retrieval: dict
    artifacts: list[Frozen]
    receipt_id: ID
    warnings: list[str]
    pending: Pending | None = None

    @model_validator(mode="after")
    def validate_evidence(self):
        if (self.execution_state == "waiting_review") != (self.pending is not None):
            raise ValueError("review state mismatch")
        if (self.execution_state == "succeeded") != (self.answer_status is not None):
            raise ValueError("answer state mismatch")
        if self.requested_mode == "evidence" and (self.external_calls or self.mode != "evidence"):
            raise ValueError("local evidence only")
        if self.mode != self.requested_mode and self.requested_mode != "auto" and not self.degradation:
            raise ValueError("undisclosed fallback")
        if self.receipt_id not in self.provenance.receipt_ids or self.effective_scope.snapshot_id != self.provenance.snapshot_id:
            raise ValueError("inconsistent provenance")
        ids = {c.citation_id for c in self.citations}
        if len(ids) != len(self.citations):
            raise ValueError("duplicate citation")
        if any(set(c.citation_ids) - ids for c in self.claims):
            raise ValueError("unknown citation")
        if any(c.association_id not in self.effective_scope.association_ids or c.source_id not in self.effective_scope.source_ids for c in self.citations):
            raise ValueError("outside scope")
        if self.mode != "numeric" and self.execution_state == "succeeded":
            if not self.retrieval or (self.answer_status in ("answered", "partial") and not self.claims):
                raise ValueError("missing retrieval or claims")
        if (self.mode == "numeric") != (self.numeric is not None):
            raise ValueError("missing or unexpected numeric context")
        if self.claims and self.answer != "\n".join(c.text for c in self.claims):
            raise ValueError("unbound answer text")
        if self.provenance.content_hash != digest(self.model_dump(exclude={"provenance"})):
            raise ValueError("session hash mismatch")
        return self


class Error(Model):
    code: ID
    message: str
    retryable: bool
    request_id: ID


class Job(Model):
    job_id: ID
    source_id: ID
    association_id: ID
    state: Literal["registered", "pending_review", "parsing", "indexing", "published", "failed"]
    searchable: bool
    reason: str
    next_action: str


Verdict = Literal["pass", "warn", "fail", "not_checked"]


class Dimensions(Model):
    identity: Verdict
    locator: Verdict
    lineage: Verdict
    integrity: Verdict
    support: Verdict


class Report(Model):
    target: Target
    receipt_id: ID
    dimensions: Dimensions
    reasons: dict
    review_state: ID
    interpretation_verified: bool


class Decision(Model):
    target: Target
    reason: ID
    operation: Literal["resolve", "annotate"]
    review_id: ID
    reviewer: ID
    receipt_id: ID
    verdict: Literal["human_verified", "disputed", "rejected"]


class ForecastContext(Model):
    session_id: ID
    task_version: ID
    series: list[Series]
    as_of_s: Seconds
    horizon_s: Positive
    target_s: Positive
    delay_s: Seconds


class Provenance(Model):
    forecast: ForecastContext | None = None
    input_hash: SHA
    task_hash: SHA
    data_hash: SHA
    spec_hash: SHA
    calculation_receipt: ID
    artifact_receipt: ID


class Artifact(Frozen):
    type: Literal["chart", "table", "form", "timeline", "evidence", "digitized_table", "digitized_curve"]
    data: list[dict]
    spec: dict
    provenance: Provenance


    @model_validator(mode="after")
    def consistent_hash(self):
        timing = self.provenance.forecast
        if timing and timing.target_s != timing.as_of_s + timing.horizon_s:
            raise ValueError("incorrect target")
        if self.provenance.data_hash != self.data_hash or digest(self.data) != self.data_hash or digest(self.spec) != self.provenance.spec_hash:
            raise ValueError("inconsistent data hash")
        return self


class Page(Model):
    items: list[dict]
    next_cursor: str | None


class Health(Model):
    status: Literal["ok", "degraded"]


class Detail(Model):
    id: ID
    version: Positive
    fields: dict


class Trace(Model):
    review_history: list[Decision]
    session_id: ID
    snapshot_id: ID
    anchors: list[Citation]
    receipt_ids: list[ID]
    reports: list[Report]


# method, URI, input, output, optional query parameters
ROUTES = [
    ("GET", "/api/health", None, Health, ""),
    ("GET", "/api/sources", None, Page, "q role cursor limit"),
    ("GET", "/api/source/{source_id}", None, Detail, ""),
    ("GET", "/api/runs", None, Page, "cursor limit"),
    ("GET", "/api/runs/{run_id}", None, Detail, ""),
    ("GET", "/api/runs/{run_id}/series/{series_id}/observations", None, Page, "cursor limit as_of_s delay_s"),
    ("POST", "/api/ask", Ask, Session, ""),
    ("GET", "/api/sessions", None, Page, "cursor limit"),
    ("GET", "/api/session/{session_id}", None, Session, "export"),
    ("GET", "/api/trace/{session_id}", None, Trace, ""),
    ("POST", "/api/verify", Target, Report, ""),
    ("GET", "/pdf/{sha256}", None, None, "association_id"),
    ("POST", "/api/uploads", Upload, Job, ""),
    ("GET", "/api/jobs/{job_id}", None, Job, ""),
    ("GET", "/api/artifacts", None, Page, "session_id cursor limit"),
    ("GET", "/api/artifacts/{artifact_id}", None, Artifact, "revision data_hash export"),
    ("POST", "/api/artifacts/{artifact_id}/recompute", Recompute, Frozen, ""),
    ("POST", "/api/review", Review, Decision, ""),
]


def generate():
    schemas = {}
    paths = {}

    def ref(model):
        schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        schemas.update(schema.pop("$defs", {}))
        schemas[model.__name__] = schema
        return {"$ref": "#/components/schemas/" + model.__name__}

    def content(model, media="application/json"):
        return {"content": {media: {"schema": ref(model)}}}

    for method, path, body, result, query in ROUTES:
        params = []
        for key in re.findall(r"{(.*?)}", path) + query.split():
            place = "path" if "{"+key+"}" in path else "query"
            shape = {"type": "string"}
            if key in ("as_of_s", "delay_s", "revision", "limit"):
                shape = {"type": "integer", "minimum": int(key in ("revision", "limit"))}
            if key in ("sha256", "data_hash"):
                shape["pattern"] = "^[0-9a-f]{64}$"
            if key == "export":
                shape["enum"] = ["json"]
            if key == "limit":
                shape["maximum"] = 100
            params.append(dict(name=key, required=place == "path" or key in ("association_id", "as_of_s", "delay_s"),
                               schema=shape, **{"in": place}))
        response = content(result) if result else {"content": {"application/pdf": {"schema": {"type": "string", "format": "binary"}}}}
        success = {"description": "Success", **response}
        codes = {Upload: ["202"], Ask: ["200", "202"], Review: ["201"], Recompute: ["201"]}.get(body, ["200"])
        if not result:
            codes.append("206")
            params.append({"name": "Range", "in": "header", "schema": {"type": "string"}})
        responses = dict.fromkeys(codes, success)
        responses["default"] = {"description": "Error", **content(Error)}
        op = {"parameters": params, "responses": responses, "security": [] if result is Health else [{"bearer": []}]}
        if body:
            op["requestBody"] = {"required": True, **content(body, "multipart/form-data" if body is Upload else "application/json")}
            if body is Review:
                op["requestBody"]["content"]["application/json"]["schema"] = {"oneOf": [ref(Review), ref(Annotation)]}
            params.append({"name": "Idempotency-Key", "in": "header", "required": True, "schema": {"type": "string", "minLength": 1}})
        paths[path] = {method.lower(): op}
    return {"openapi": "3.1.0", "info": {"title": "CO2PR design", "version": "1.0.0"},
            "paths": paths, "components": {"schemas": schemas, "securitySchemes": {"bearer": {"type": "http", "scheme": "bearer"}}}}


if __name__ == "__main__":
    (ROOT / "openapi.json").write_text(json.dumps(generate(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
