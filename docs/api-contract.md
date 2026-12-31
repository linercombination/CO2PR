# API 契约与使用案例（v1）

日期：2026-12-31  
定位：CO2PR-Notebook 的 HTTP API v1 目标契约与受控 CLI 导入接口，规定路径、字段、错误、鉴权与每个接口的使用案例。首期（P0–P6，NotebookLM）先实现文献证据问答所需接口；时序/数值与 View Artifact 接口后置到 P7–P8（见 [阶段验收](phased-acceptance.md)）。当前 [server.py](../co2pr_nb/server.py) 是 MVP，尚未实现本契约的全部接口。

关联：[01 交互与工作台](architecture/functional/01-interaction-workspace.md)、[04 共用工具](architecture/functional/04-shared-tools.md)、[05 数值分析](architecture/functional/05-numeric-analysis.md)、[06 寻踪与核验](architecture/functional/06-provenance-receipts.md)、[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[09 View Artifact](architecture/functional/09-view-artifacts.md)。

> 本契约按已暂定的“实验/运行 + 多条独立信号序列”模型编写：`run_id` 标识一次实验/运行，`series_id` 标识其中的一条信号序列（如 FE、槽压、电流密度）；每条序列有自己的时间轴、单位、缺失与来源。`science_series` 与相关数据表修订在 P7 数值数据契约冻结时同步到 05/08；接口形状现在冻结，数值数据 schema 后置。
>
> **首期/后置范围**：首期实现健康检查、来源、文献 `/api/ask`、会话、文献 trace/verify、PDF、上传/作业与文献人工复核；时序预测、数值比较/评分、运行/观测读取、View Artifact、重算与 `co2pr runs ingest` 在 P7 实现。接口总览的“实施阶段”列是唯一范围标注；后置接口仍保留完整契约与使用案例，不删除。

## 1. 通用约定

### 1.1 Base URL 与版本

- 本地 Base URL：`http://127.0.0.1:8765`（示例用环境变量 `BASE`）。
- HTTP 路径统一以 `/api` 开头；PDF 由 `/pdf/{sha256}` 提供。
- v1 以本文件和生成的 OpenAPI `info.version=1.0.0` 为准；兼容性变更只新增可选字段，破坏性变更走 `/api/v2`。
- 本文件所有示例中的哈希、ID、时间和引文均为**演示数据**，不是某篇真实论文的核验结果。
- 每个正式接口都至少给出一个使用案例；`/api/ask` 覆盖文献问答、数值预测、数值比较与显式评分四个案例。兼容别名不视为正式接口，不给独立案例。

### 1.2 鉴权与 actor

- 本地 v1 只监听回环地址；`GET` 接口和 `/api/health` 在回环内不强制 token。
- 所有 `POST` 接口必须带 `Authorization: Bearer $CO2PR_OPERATOR_TOKEN`；token 由部署环境生成并关联一个本地操作员（例如 `researcher-a`）。管理/实现侧不得把 token 注入模型上下文或 Runtime 的工具参数。
- 服务端从 token 解析操作员身份，**不接受请求体自报 actor**。`/api/review` 的服务端 actor 固定为 `human`，`reviewer` 取操作员姓名；Runtime/模型不能调用该通道。
- 服务绑定非回环地址时，必须由网关/反向代理对**所有**请求做认证与限流；否则不得暴露。多用户、OAuth、细粒度权限属于后续扩展，不在 v1 内。

### 1.3 请求、响应与分页

- JSON 使用 UTF-8；时间戳为 UTC ISO-8601（如 `2026-12-31T08:30:00Z`）。
- 数值运行时间使用“相对该运行 `time_zero` 的秒数”：`as_of_s`、`delay_s`、`horizon_s`、`window_s`、`t_s`；观测的 `available_at` 为 UTC 时间戳。
- 列表响应使用资源名 + `next_cursor`；分页参数为 `limit`（默认 50，最大 200）和 `cursor`（不透明字符串）。示例中 `next_cursor` 为 `null` 表示没有下一页。
- 成功响应不统一包一层 `data`；各接口使用本文件定义的资源结构。错误统一使用 1.4 的错误信封。
- 关键响应带 `receipt_id`；完整回执可通过回执查询/审计接口或本地回执表复核。

### 1.4 错误格式与 HTTP 状态

```json
{
  "error": {
    "code": "invalid_request",
    "message": "as_of_s is required for forecast",
    "details": {"field": "numeric.as_of_s"},
    "retryable": false
  },
  "request_id": "req_20261231_0001"
}
```

| 情况 | `error.code` | HTTP |
| --- | --- | --- |
| 未认证/运算符 token 缺失或错误 | `unauthorized` | 401 |
| 无权限（如非人工通道调用 review、越权操作） | `not_allowed` | 403 |
| 参数不合法/业务校验失败 | `invalid_request` | 400 或 422 |
| 对象不存在 | `not_found` | 404 |
| 幂等键冲突/哈希不一致/唯一约束冲突 | `conflict`、`hash_mismatch` | 409 |
| 预算超限 | `budget_exceeded` | 429 |
| 超时 | `timeout` | 504 |
| 解析版本/定位不匹配 | `parse_mismatch` | 422 |
| 依赖（DB/FAISS/模型/原件）不可用 | `dependency_unavailable`、`source_unavailable` | 503 |
| 未预期内部错误 | `internal_error` | 500 |

`insufficient_evidence` 和 `insufficient_data` 是正常的弃答/说明不足状态，返回 `200` 并在响应 `status` 中体现，不当作 HTTP 错误。所有错误响应不得包含堆栈、原始 PDF 内容或 sealed 数据。

### 1.5 幂等、回执与副作用

- `POST /api/uploads` 以 SHA-256 去重；`POST /api/artifacts/{id}/recompute`、`POST /api/ask` 等可选带 `Idempotency-Key`；重复请求返回同一结果/回执，不重复写业务行。
- 每次写操作写 `tool_calls` 与回执；响应中的 `receipt_id` 用于审计。预测/比较/评分/工件都带来源与版本；回执不可改写。
- `/api/review` 只追加 `human_reviews`，不改写原始观测、引用或旧回执；更正以新记录保留历史。

## 2. 接口总览

| 接口 | 用途 | 鉴权 | 实施阶段 | 使用案例 |
| --- | --- | --- | --- | --- |
| `GET /api/health` | 服务与组件健康 | 本地 GET | 首期 P3 | 第 3 节 |
| `GET /api/sources` | 来源列表/检索 | 本地 GET | 首期 P3 | 第 3 节 |
| `GET /api/source/{source_id}` | 单篇来源详情 | 本地 GET | 首期 P3 | 第 3 节 |
| `GET /api/runs` | 数值运行列表 | 本地 GET | 后置 P7 | 第 4 节 |
| `GET /api/runs/{run_id}` | 运行与信号序列详情 | 本地 GET | 后置 P7 | 第 4 节 |
| `GET /api/runs/{run_id}/series/{series_id}/observations` | 观测读取 | 本地 GET | 后置 P7 | 第 4 节 |
| `POST /api/ask` | 文献问答 / 数值任务 / 显式评分 | Bearer | 首期 P3（文献）；后置 P7（numeric） | 第 5 节（文献、预测、比较、评分四个案例） |
| `GET /api/session/{session_id}` | 会话回放 | 本地 GET | 首期 P3 | 第 5 节 |
| `GET /api/trace/{session_id}` | 出处链 | 本地 GET | 首期 P4 | 第 5 节 |
| `POST /api/verify` | 引用/工件核验 | Bearer | 首期 P4（文献）；后置 P7（数值/工件） | 第 5 节 |
| `GET /pdf/{sha256}` | 只读 PDF（Range） | 本地 GET | 首期 P3 | 第 5 节 |
| `POST /api/uploads` | 上传 PDF/SI/源表/图并登记 | Bearer | 首期 P3 | 第 6 节 |
| `GET /api/jobs/{job_id}` | 解析/登记作业状态 | 本地 GET | 首期 P3 | 第 6 节 |
| `GET /api/artifacts` | 工件列表 | 本地 GET | 后置 P7 | 第 6 节 |
| `GET /api/artifacts/{artifact_id}` | 工件详情/指定 revision | 本地 GET | 后置 P7 | 第 6 节 |
| `POST /api/artifacts/{artifact_id}/recompute` | 权威重算生成新 revision | Bearer | 后置 P7 | 第 6 节 |
| `POST /api/review` | 人工复核/确认 | Bearer（人工） | 首期 P4（文献对象）；后置 P7（数值/工件） | 第 7 节 |
| CLI `co2pr runs ingest` | 数值 run/series 受控入库 | 本机 CLI | 后置 P7 | 第 8 节 |

> `/api/runs*`、`/api/artifacts*`、`/api/review` 与 `/api/jobs*` 是本契约新增的接口；当前 `server.py` 尚未实现。`/api/jobs*` 与上传接口在首期 P3 落地，`/api/runs*`、`/api/artifacts*`、数值 `/api/ask` 与数值人工复核在 P7 落地。运行级资格/QC 在 P7 数据契约中定义；本契约暂不在 `runs` 响应中暴露 `eligibility` 字段，确定后作为可选字段向后兼容加入。

## 3. 系统与来源

### GET /api/health

**用途**：检查 API 进程、DB、检索索引、MinerU 与 LangSmith 配置状态。**鉴权**：无。

**使用案例**

```bash
curl -sS "$BASE/api/health"
```

```json
{
  "status": "ok",
  "version": "1.0.0",
  "components": {
    "db": "ok",
    "fts": "ok",
    "faiss": "ok",
    "mineru": "ok",
    "langsmith": "disabled"
  },
  "time": "2026-12-31T08:30:00Z"
}
```

`status` 为 `ok`/`degraded`；组件不可用时标 `unavailable`，并在响应中说明，不用健康检查结果代替业务错误。

### GET /api/sources

**用途**：来源列表与检索（按标题/作者/DOI/venue/reason 关键词、decision 过滤）。**鉴权**：本地 GET。

| 参数 | 位置 | 必填 | 说明 |
| --- | --- | --- | --- |
| `q` | query | 否 | 关键词模糊匹配 |
| `decision` | query | 否 | `core` / `topic` / `method` / `background` |
| `limit` | query | 否 | 默认 50，最大 200 |
| `cursor` | query | 否 | 上一页返回的不透明游标 |

**响应**：`sources` 为来源摘要数组；每项至少含 `source_id`、`title`、`authors`、`year`、`venue`、`doi`、`decision`、`parse_status`、`page_count`、`pdf_url`；同时返回 `next_cursor`。

**使用案例**

```bash
curl -sS "$BASE/api/sources?decision=topic&limit=1"
```

```json
{
  "sources": [
    {
      "source_id": "F0001",
      "title": "Ga-Cu Interfaces Tune Oxygenated C2-Intermediate Stabilization for Selective C2+ Formation in CO2 Electroreduction",
      "authors": "Liu, Huan; Yang, Chenghan; Bian, Tong; Yu, Huijun; Zhou, Yuming; Zhang, Yiwei",
      "year": 2026,
      "venue": "ACS APPLIED MATERIALS & INTERFACES",
      "doi": "10.1021/acsami.6c18422",
      "decision": "topic",
      "parse_status": "ok",
      "page_count": 12,
      "pdf_url": "/pdf/69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e"
    }
  ],
  "next_cursor": null
}
```

### GET /api/source/{source_id}

**用途**：单篇来源的 metadata、决策信息、原件/解析状态与 PDF 入口。**鉴权**：本地 GET。

**使用案例**

```bash
curl -sS "$BASE/api/source/F0001"
```

```json
{
  "source_id": "F0001",
  "record_id": "F0001",
  "title": "Ga-Cu Interfaces Tune Oxygenated C2-Intermediate Stabilization for Selective C2+ Formation in CO2 Electroreduction",
  "authors": "Liu, Huan; Yang, Chenghan; Bian, Tong; Yu, Huijun; Zhou, Yuming; Zhang, Yiwei",
  "year": 2026,
  "venue": "ACS APPLIED MATERIALS & INTERFACES",
  "doi": "10.1021/acsami.6c18422",
  "decision": "topic",
  "abstract": "（略；实际为数据库中的摘要全文）",
  "artifacts": [
    {
      "sha256": "69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e",
      "filename": "Liu2026_Interfaces.pdf",
      "role": "main",
      "parse_id": "p_684806eecba23bea",
      "parse_status": "ok",
      "page_count": 12
    }
  ],
  "pdf_url": "/pdf/69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e"
}
```

完整性校验、原件 SHA 与低文本/OCR 信息可从 `artifacts` 与 `/api/verify` 获取；本接口不返回原始 PDF 字节。

## 4. 数值运行数据

### GET /api/runs

**用途**：列出已入库的运行及其信号序列，供 UI 选择 run/series。**鉴权**：本地 GET。

| 参数 | 位置 | 必填 | 说明 |
| --- | --- | --- | --- |
| `study` / `product` / `device` | query | 否 | 条件过滤 |
| `limit` | query | 否 | 默认 50，最大 200 |
| `cursor` | query | 否 | 分页游标 |

**响应字段**：每项含 `run_id`、`study`、`doi`、`device`、`product`、`condition_key`、`group_key`、`series`；`series` 每项含 `series_id`、`signal_code`、`canonical_unit`、`time_unit`、`row_count`。

**使用案例**

```bash
curl -sS "$BASE/api/runs?product=CO&device=MEA&limit=20"
```

```json
{
  "runs": [
    {
      "run_id": "run_piperion_001",
      "study": "Weseler/PiperION",
      "doi": "10.1000/piperion",
      "device": "MEA",
      "product": "CO",
      "condition_key": "galvanostatic_100mA_cm2",
      "group_key": "piperion-2024",
      "series": [
        {"series_id": "ser_fe", "signal_code": "FE_CO", "canonical_unit": "fraction", "time_unit": "s", "row_count": 120},
        {"series_id": "ser_pot", "signal_code": "cell_voltage", "canonical_unit": "V", "time_unit": "s", "row_count": 120}
      ]
    }
  ],
  "next_cursor": null
}
```

示例中的 `run_piperion_*` 为演示 ID。实际运行资格/QC 字段待 P7 数值数据契约冻结后以可选字段加入。

### GET /api/runs/{run_id}

**用途**：读取运行身份、条件、来源与全部信号序列的元数据。**鉴权**：本地 GET。

**使用案例**

```bash
curl -sS "$BASE/api/runs/run_piperion_001"
```

```json
{
  "run_id": "run_piperion_001",
  "study": "Weseler/PiperION",
  "doi": "10.1000/piperion",
  "device": "MEA",
  "product": "CO",
  "condition_key": "galvanostatic_100mA_cm2",
  "control": "galvanostatic",
  "group_key": "piperion-2024",
  "time_zero": "experiment_start",
  "sources": [
    {"kind": "author_txt", "sha256": "b7c4e2f1a9d0386c5e4f1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6", "uri": "data/sources/b7c4e2f1a9d0386c5e4f1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6.txt", "locator": "column FE_CO"}
  ],
  "series": [
    {
      "series_id": "ser_fe",
      "signal_code": "FE_CO",
      "time_column": "time_s",
      "value_column": "FE_CO",
      "time_unit": "s",
      "input_unit": "percent",
      "canonical_unit": "fraction",
      "row_count": 120,
      "missing_count": 2,
      "t_min_s": 0,
      "t_max_s": 7140
    }
  ]
}
```

### GET /api/runs/{run_id}/series/{series_id}/observations

**用途**：读取一条序列的观测（审阅/复核/表格展示）；不用于绕过 `run.query` 的 as-of 可见性做预测。**鉴权**：本地 GET。

| 参数 | 位置 | 必填 | 说明 |
| --- | --- | --- | --- |
| `t_from` / `t_to` | query | 否 | 相对运行时间零点的秒区间 |
| `limit` / `cursor` | query | 否 | 分页 |

**使用案例**

```bash
curl -sS "$BASE/api/runs/run_piperion_001/series/ser_fe/observations?t_from=0&t_to=7200&limit=100"
```

```json
{
  "observations": [
    {
      "physical_row": 42,
      "t_raw": "3600",
      "t_s": 3600,
      "raw_value": "92.4",
      "raw_text": "92.4 %",
      "value": 0.924,
      "unit": "fraction",
      "missing": false,
      "available_at": "2026-12-31T08:00:00Z",
      "delay_s": 0,
      "flags": {"event": "none", "censored": false, "qc": []}
    }
  ],
  "next_cursor": null
}
```

`value` 为规范单位下的值；`raw_value/raw_text` 不可被接口改写。观测查询接口返回原始可见性，不替代 `forecast.trend` 的 as-of 过滤。

## 5. 问答、会话、核验与 PDF

### POST /api/ask

**用途**：统一问答入口。文献问题以及带 `numeric` 上下文的数值预测/比较/显式评分都经 Runtime 执行；文献回答生成 claims/citations，数值任务生成 artifact 引用。**鉴权**：Bearer token。

**请求字段**

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `question` | 是 | 1–1000 字符；保留用户原问题 |
| `scope` | 否 | 默认 `all`；`all` / `core` / `topic` / `method` / `background` / `source:<id>` |
| `mode` | 否 | `auto` / `evidence` / `llm`；数值动作时忽略 |
| `numeric` | 否 | 显式数值上下文；结构见下文四个数值案例 |

**响应字段**

| 字段 | 说明 |
| --- | --- |
| `session_id` | 会话 ID；`thread_id=session_id` |
| `question` / `scope` | 请求回显；`scope` 为 `{label}` |
| `mode` | 实际执行模式：`evidence`、`llm` 或 `numeric` |
| `model` | 实际使用的模型；无则为空串 |
| `status` | `answered` / `partial` / `evidence_only` / `insufficient_evidence` / `insufficient_data` |
| `answer` | 回答文本；数值任务引用 artifact，不自行算数 |
| `claims` / `citations` | 文献回答的逐 claim 结构与引用卡片；数值任务为空数组 |
| `artifacts` | 工件引用数组：`{artifact_id, revision, type, title}`；无则空数组 |
| `numeric` | 数值任务回显：`action`、`series`、`as_of_s`、`delay_s`、`horizon_s`、`window_s`、`model`、`receipt_id` 等；文献问答省略 |
| `retrieval` | 检索摘要：`terms`、`fts_query`、`scope`、`candidate_count`、`reason`；无数值任务为空对象 |
| `note` | 回退/低文本/降级说明 |
| `langsmith_run_id` | 若启用 LangSmith，旁路 trace ID；未启用为 `null` |
| `receipt_id` | 本次问答的回执 ID |

**`numeric` 字段**

| 字段 | 适用动作 | 必填 | 说明 |
| --- | --- | --- | --- |
| `action` | 全部 | 是 | `forecast` / `compare` / `score` |
| `series` | forecast、compare | 是 | `{run_id, series_id}` 数组；forecast 恰好一条，compare 两条以上（同 `signal_code`、同规范单位） |
| `as_of_s` / `delay_s` | forecast、compare | `as_of_s` 必填；`delay_s` 默认 0 | 相对该 run `time_zero` 的秒数 |
| `horizon_s` | forecast | 是 | 预测时域（秒） |
| `window_s` | compare | 是 | `{start, end}`，相对时间零点的秒区间 |
| `model` | forecast | 是 | 基线或零样本模型标识；版本入回执 |
| `params` | forecast、compare | 否 | 模型/比较参数；规范化后入哈希 |
| `condition_fields` | compare | 否 | 对外展示的可比条件字段 |
| `artifact_id` / `revision` | score | 是 | 被评分工件；revision 缺省为最新 |
| `metrics` | score | 是 | 事前冻结的指标集合，如 `MAE`、`RMSE` |

#### 文献问答

**使用案例 1：文献问答**

```bash
curl -sS -X POST "$BASE/api/ask" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"question":"How do Ga-Cu interfaces affect C2+ selectivity?","scope":"all","mode":"auto"}'
```

```json
{
  "session_id": "s_20261231T083000_a1b2c3",
  "question": "How do Ga-Cu interfaces affect C2+ selectivity?",
  "scope": {"label": "all"},
  "mode": "evidence",
  "model": "",
  "status": "evidence_only",
  "answer": "未调用语言模型：以下为与问题最相关的原文摘录（直接引用，未改写）。",
  "claims": [
    {
      "claim_id": "c_s_20261231T083000_a1b2c3_01",
      "text": "Ga-Cu interfaces stabilize oxygenated C2 intermediates and promote C2+ formation.",
      "verification": "extracted",
      "citations": [
        {
          "citation_id": "cit_s_20261231T083000_a1b2c3_01",
          "evidence_id": "ev_7f2a1c9d4e6b8a0c",
          "chunk_uid": "ch_69f37eafe6d8e52e:003:0012-0460",
          "quote": "Ga-Cu interfaces stabilize oxygenated C2 intermediates and promote C2+ formation.",
          "page": 3,
          "sha256": "69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e",
          "source_id": "F0001",
          "title": "Ga-Cu Interfaces Tune Oxygenated C2-Intermediate Stabilization for Selective C2+ Formation in CO2 Electroreduction",
          "authors": "Liu, Huan; et al.",
          "year": 2026,
          "venue": "ACS APPLIED MATERIALS & INTERFACES",
          "doi": "10.1021/acsami.6c18422",
          "score": 0.912,
          "pdf_url": "/pdf/69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e#page=3"
        }
      ]
    }
  ],
  "citations": [
    {
      "citation_id": "cit_s_20261231T083000_a1b2c3_01",
      "evidence_id": "ev_7f2a1c9d4e6b8a0c",
      "chunk_uid": "ch_69f37eafe6d8e52e:003:0012-0460",
      "quote": "Ga-Cu interfaces stabilize oxygenated C2 intermediates and promote C2+ formation.",
      "page": 3,
      "sha256": "69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e",
      "source_id": "F0001",
      "title": "Ga-Cu Interfaces Tune Oxygenated C2-Intermediate Stabilization for Selective C2+ Formation in CO2 Electroreduction",
      "authors": "Liu, Huan; et al.",
      "year": 2026,
      "venue": "ACS APPLIED MATERIALS & INTERFACES",
      "doi": "10.1021/acsami.6c18422",
      "score": 0.912,
      "pdf_url": "/pdf/69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e#page=3"
    }
  ],
  "artifacts": [],
  "retrieval": {
    "terms": ["ga", "cu", "c2"],
    "fts_query": "\"ga\" OR \"cu\" OR \"c2\"",
    "scope": "all",
    "candidate_count": 8,
    "reason": ""
  },
  "langsmith_run_id": null,
  "note": "",
  "receipt_id": "r_ask_7c1d9a2b3c4d5e6f"
}
```

#### 数值预测

**使用案例 2：数值预测**

显式传入 `numeric` 时，字段优先于自然语言解析；`series` 必须恰好一条。`as_of_s`/`delay_s`/`horizon_s` 均相对该运行的 `time_zero`，单位为秒。

```bash
curl -sS -X POST "$BASE/api/ask" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d @- <<'JSON'
{
  "question": "PiperION FE_CO 未来 1 小时趋势？",
  "scope": "all",
  "mode": "auto",
  "numeric": {
    "action": "forecast",
    "series": [{"run_id": "run_piperion_001", "series_id": "ser_fe"}],
    "as_of_s": 7200,
    "delay_s": 0,
    "horizon_s": 3600,
    "model": "persistence",
    "params": {}
  }
}
JSON
```

```json
{
  "session_id": "s_20261231T083500_d4e5f6",
  "question": "PiperION FE_CO 未来 1 小时趋势？",
  "scope": {"label": "all"},
  "mode": "numeric",
  "model": "persistence",
  "status": "answered",
  "answer": "根据可见历史与 persistence 基线生成预测，详见工件。",
  "claims": [],
  "citations": [],
  "artifacts": [
    {"artifact_id": "art_piperion_fe_co_early", "revision": 3, "type": "chart", "title": "PiperION FE_CO 早期趋势预测（as-of 7200 s）"}
  ],
  "numeric": {
    "action": "forecast",
    "series": [{"run_id": "run_piperion_001", "series_id": "ser_fe"}],
    "as_of_s": 7200,
    "delay_s": 0,
    "horizon_s": 3600,
    "model": "persistence",
    "receipt_id": "r_fcst_4b2c1d9e8f7a6b5c"
  },
  "retrieval": {},
  "langsmith_run_id": null,
  "note": "",
  "receipt_id": "r_ask_0a1b2c3d4e5f6a7b"
}
```

#### 数值比较

**使用案例 3：数值比较**

`compare` 的 `series` 为两条以上同信号序列（同 `signal_code`、同规范单位）；服务端不排名、不做因果。`window_s` 为相对时间零点的时间窗，示例为 0–7200 s。

```bash
curl -sS -X POST "$BASE/api/ask" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d @- <<'JSON'
{
  "question": "比较两个 PiperION 运行的 FE_CO 早期表现",
  "scope": "all",
  "mode": "auto",
  "numeric": {
    "action": "compare",
    "series": [
      {"run_id": "run_piperion_001", "series_id": "ser_fe"},
      {"run_id": "run_piperion_002", "series_id": "ser_fe"}
    ],
    "window_s": {"start": 0, "end": 7200},
    "as_of_s": 7200,
    "delay_s": 0,
    "condition_fields": ["current_density", "electrolyte"]
  }
}
JSON
```

```json
{
  "session_id": "s_20261231T084500_1a2b3c",
  "question": "比较两个 PiperION 运行的 FE_CO 早期表现",
  "scope": {"label": "all"},
  "mode": "numeric",
  "model": "",
  "status": "answered",
  "answer": "同一时间窗、同一信号与规范单位下比较；详见比较表，结果不构成排名或因果结论。",
  "claims": [],
  "citations": [],
  "artifacts": [
    {"artifact_id": "art_piperion_fe_compare", "revision": 1, "type": "table", "title": "PiperION FE_CO 同窗比较（0–7200 s）"}
  ],
  "numeric": {
    "action": "compare",
    "series": [
      {"run_id": "run_piperion_001", "series_id": "ser_fe"},
      {"run_id": "run_piperion_002", "series_id": "ser_fe"}
    ],
    "as_of_s": 7200,
    "delay_s": 0,
    "window_s": {"start": 0, "end": 7200},
    "receipt_id": "r_cmp_6a5b4c3d2e1f0a9b"
  },
  "retrieval": {},
  "langsmith_run_id": null,
  "note": "",
  "receipt_id": "r_ask_9f8e7d6c5b4a3f2e"
}
```

#### 显式评分

**使用案例 4：显式评分**

`action=score` 必须显式提交工件引用与指标；只在人工显式评分时读取项目内 `science_observation` 的目标窗，不读取 sealed；不会在普通预测请求中自动触发。

```bash
curl -sS -X POST "$BASE/api/ask" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d @- <<'JSON'
{
  "question": "对 FE_CO 预测工件做显式事后评分",
  "scope": "all",
  "mode": "auto",
  "numeric": {
    "action": "score",
    "artifact_id": "art_piperion_fe_co_early",
    "revision": 3,
    "metrics": ["MAE", "RMSE"]
  }
}
JSON
```

```json
{
  "session_id": "s_20261231T085000_f6e7d8",
  "question": "对 FE_CO 预测工件做显式事后评分",
  "scope": {"label": "all"},
  "mode": "numeric",
  "model": "",
  "status": "answered",
  "answer": "已按目标时刻配对并计算显式评分；分母、排除数与失败清单见评分表。",
  "claims": [],
  "citations": [],
  "artifacts": [
    {"artifact_id": "art_piperion_fe_co_score", "revision": 1, "type": "table", "title": "FE_CO 显式评分（as-of 7200 s）"}
  ],
  "numeric": {
    "action": "score",
    "artifact_id": "art_piperion_fe_co_early",
    "revision": 3,
    "metrics": ["MAE", "RMSE"],
    "receipt_id": "r_score_2c3d4e5f6a7b8c9d"
  },
  "retrieval": {},
  "langsmith_run_id": null,
  "note": "",
  "receipt_id": "r_ask_1f2e3d4c5b6a7988"
}
```

### GET /api/session/{session_id}

**用途**：按 session 回放答案、claims、citations、工件与检索摘要。**鉴权**：本地 GET。响应结构与 `/api/ask` 相同（不含数值任务的瞬时请求字段）。

**使用案例**

```bash
curl -sS "$BASE/api/session/s_20261231T084000_e4f5a6"
```

```json
{
  "session_id": "s_20261231T084000_e4f5a6",
  "question": "Does the corpus contain a 10,000 h MEA stability test?",
  "scope": {"label": "all"},
  "mode": "evidence",
  "model": "",
  "status": "insufficient_evidence",
  "answer": "当前范围内没有检索到与该问题直接相关的原文片段。未命中只表示当前索引与范围未找到，不等于原文献不存在该结论。",
  "claims": [],
  "citations": [],
  "artifacts": [],
  "retrieval": {"terms": ["mea", "stability"], "fts_query": "\"mea\" OR \"stability\"", "scope": "all", "candidate_count": 0, "reason": "no candidate chunks"},
  "langsmith_run_id": null,
  "note": "识别到的检索词：mea, stability",
  "receipt_id": "r_ask_3a4b5c6d7e8f9a0b"
}
```

### GET /api/trace/{session_id}

**用途**：返回会话 claims 与 citations 的完整出处链（claim → citation → evidence_span/chunk → parse → artifact SHA → source）。**鉴权**：本地 GET。

**使用案例**

```bash
curl -sS "$BASE/api/trace/s_20261231T083000_a1b2c3"
```

```json
{
  "session": {
    "session_id": "s_20261231T083000_a1b2c3",
    "question": "How do Ga-Cu interfaces affect C2+ selectivity?",
    "mode": "evidence",
    "status": "evidence_only"
  },
  "claims": [
    {"claim_id": "c_s_20261231T083000_a1b2c3_01", "text": "Ga-Cu interfaces stabilize oxygenated C2 intermediates and promote C2+ formation.", "verification": "extracted"}
  ],
  "citations": [
    {
      "citation_id": "cit_s_20261231T083000_a1b2c3_01",
      "claim_id": "c_s_20261231T083000_a1b2c3_01",
      "page": 3,
      "quote": "Ga-Cu interfaces stabilize oxygenated C2 intermediates and promote C2+ formation.",
      "chunk_uid": "ch_69f37eafe6d8e52e:003:0012-0460",
      "chain": {
        "parse_id": "p_684806eecba23bea",
        "parser": "mineru",
        "parser_version": "1.0.0",
        "config_hash": "sha256:4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c",
        "parse_status": "ok",
        "parse_page_count": 12,
        "char_start": 1200,
        "char_end": 1650,
        "sha256": "69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e",
        "storage_kind": "zotero_path",
        "source_uri": "C:/Users/example/Zotero/storage/Liu2026_Interfaces.pdf",
        "source_id": "F0001",
        "record_id": "F0001",
        "zotero_item_key": "DEMOITEM",
        "doi": "10.1021/acsami.6c18422",
        "title": "Ga-Cu Interfaces Tune Oxygenated C2-Intermediate Stabilization for Selective C2+ Formation in CO2 Electroreduction",
        "year": 2026,
        "venue": "ACS APPLIED MATERIALS & INTERFACES"
      }
    }
  ]
}
```

### POST /api/verify

**用途**：按目标对象核验引用/工件；重算 SHA、重读原件或重抽页，核对 quote/定位、哈希与 provenance；写 `verify` 回执。**鉴权**：Bearer token。

**请求字段**：`target_type`（如 `citation`、`claim`、`artifact`、`run`、`session`）、`target_ref`、`levels`（可选；默认按 06 的全部分层维度）。`target_type`/`target_ref` 必须解析到唯一对象；无效对象返回 `not_found`。

**使用案例**

```bash
curl -sS -X POST "$BASE/api/verify" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"target_type":"citation","target_ref":"cit_s_20261231T083000_a1b2c3_01"}'
```

```json
{
  "target_type": "citation",
  "target_ref": "cit_s_20261231T083000_a1b2c3_01",
  "checked": 1,
  "passed": 1,
  "failed": 0,
  "results": [
    {
      "ok": true,
      "issues": [],
      "warnings": [],
      "checks": {
        "sha256_verified": true,
        "quote_in_page": true,
        "quote_in_fresh_extraction": true
      }
    }
  ],
  "receipt_id": "r_verify_8b7a6c5d4e3f2a1b"
}
```

### GET /pdf/{sha256}

**用途**：按 artifact 登记的 SHA-256 打开只读 PDF，支持 Range；不接受任意路径。**鉴权**：本地 GET。

**使用案例**（取前 1024 字节）

```bash
curl -sS -D - -H "Range: bytes=0-1023" \
  "$BASE/pdf/69f37eafe6d8e52e8b3fe0c0a9fb0feccc22ef7d68a090cad0ba52ed293d9b8e" \
  -o page0.bin
```

```text
HTTP/1.1 206 Partial Content
Content-Type: application/pdf
Accept-Ranges: bytes
Content-Range: bytes 0-1023/5390524
Content-Length: 1024
```

非法 SHA 返回 400 `invalid_request`；未登记返回 404 `not_found`；文件缺失返回 503 `source_unavailable`。前端用 `#page=N` 跳页；本接口不返回解析文本或证据摘录。


## 6. 上传、作业与工件

### POST /api/uploads

**用途**：上传 PDF、SI、源表或图，计算 SHA、登记 artifact 并启动解析/登记作业。**鉴权**：Bearer token。

**请求**：`multipart/form-data`，字段如下：

| 字段 | 必填 | 说明 |
| --- | --- | --- |
| `file` | 是 | PDF / XLSX / CSV / TXT / 图片等；大小与类型按部署配置校验 |
| `role` | 是 | `main` / `si` / `source_data` / `figure` |
| `title` | 否 | 展示名；缺省用文件名 |
| `source_id` | 否 | 关联既有来源；缺省时由服务端创建上传来源 |
| `parse` | 否 | `true` 时启动解析作业（PDF/SI）；默认 `false` |
| `source_ref` | 否 | 来源说明/DOI/工作表定位等 |

**响应**：`202 Accepted`，返回 `job_id`（用于轮询）/ `sha256` / `role` / `filename` / `receipt_id`。同一 SHA 重复上传幂等。

**使用案例**

```bash
curl -sS -X POST "$BASE/api/uploads" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -F "file=@FE_PiperION.txt" \
  -F "role=source_data" \
  -F "title=FE_PiperION" \
  -F "parse=false"
```

```json
{
  "status": "accepted",
  "job_id": "job_9c2e1f3a4b5c",
  "sha256": "b7c4e2f1a9d0386c5e4f1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6",
  "filename": "FE_PiperION.txt",
  "role": "source_data",
  "receipt_id": "r_upload_1a2b3c4d5e6f7081"
}
```

先上传作者表得到 `sha256`，再用第 8 节的 CLI 把该 artifact 入库为 run/series。`parse=true` 时上传接口只返回作业 ID，解析结果从 `/api/jobs/{job_id}` 读取；文件缺失/类型非法分别返回 `source_unavailable`/`invalid_request`。

### GET /api/jobs/{job_id}

**用途**：查询上传/解析/登记作业的状态与结果。**鉴权**：本地 GET。

**响应字段**：`job_id`、`kind`、`status`（`queued`/`running`/`succeeded`/`failed`）、`progress`、`result`、`error`、`receipt_id`。作业失败不丢回执；部分解析结果必须标 warning。

**使用案例**

```bash
curl -sS "$BASE/api/jobs/job_9c2e1f3a4b5c"
```

```json
{
  "job_id": "job_9c2e1f3a4b5c",
  "kind": "upload.register",
  "status": "succeeded",
  "progress": 1.0,
  "result": {
    "sha256": "b7c4e2f1a9d0386c5e4f1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6",
    "role": "source_data",
    "source_id": "F0147"
  },
  "error": null,
  "receipt_id": "r_upload_1a2b3c4d5e6f7081"
}
```

### GET /api/artifacts

**用途**：列出输出工件（chart/table/form/timeline/evidence/digitized_*）；按会话、运行或类型过滤。**鉴权**：本地 GET。

| 参数 | 位置 | 必填 | 说明 |
| --- | --- | --- | --- |
| `session_id` | query | 否 | 只看该会话产生的工件 |
| `run_id` | query | 否 | 引用该运行的工件 |
| `type` | query | 否 | 工件类型 |
| `limit` / `cursor` | query | 否 | 分页 |

**使用案例**

```bash
curl -sS "$BASE/api/artifacts?run_id=run_piperion_001&type=chart&limit=20"
```

```json
{
  "artifacts": [
    {
      "artifact_id": "art_piperion_fe_co_early",
      "revision": 3,
      "type": "chart",
      "title": "PiperION FE_CO 早期趋势预测（as-of 7200 s）",
      "session_id": "s_20261231T083500_d4e5f6"
    }
  ],
  "next_cursor": null
}
```

### GET /api/artifacts/{artifact_id}

**用途**：读取一个工件的指定 revision（默认最新）。**鉴权**：本地 GET。`revision` 缺省取最新版；旧 revision 始终只读可回查。

**使用案例**

```bash
curl -sS "$BASE/api/artifacts/art_piperion_fe_co_early?revision=3"
```

```json
{
  "artifact_id": "art_piperion_fe_co_early",
  "revision": 3,
  "type": "chart",
  "schema_version": "1",
  "title": "PiperION FE_CO 早期趋势预测（as-of 7200 s）",
  "session_id": "s_20261231T083500_d4e5f6",
  "data": {
    "schema": {
      "x": {"name": "time_s", "unit": "s"},
      "y": {"name": "FE_CO", "unit": "fraction"},
      "series": ["actual", "prediction"]
    },
    "rows": [
      {"time_s": 7200, "actual": 0.190, "prediction": null},
      {"time_s": 10800, "actual": null, "prediction": 0.195}
    ]
  },
  "spec": {
    "chart_spec": {"chartType": "Line Chart", "encodings": {"x": "time_s", "y": "FE_CO", "series": "series"}},
    "semantic_types": {"time_s": "Quantity", "FE_CO": "Quantity"},
    "theme_spec": "economist"
  },
  "provenance": {
    "tool": "forecast.trend",
    "tool_version": "1.0.0",
    "run_ids": ["run_piperion_001"],
    "series_ids": ["ser_fe"],
    "params": {"as_of_s": 7200, "delay_s": 0, "horizon_s": 3600, "model": "persistence"},
    "data_hash": "sha256:6f0f0e1d2c3b4a5968778695a4b3c2d1e0f9e8d7c6b5a4938271605f4e3d2c1b",
    "flint_version": "1.1.0",
    "receipt_id": "r_fcst_4b2c1d9e8f7a6b5c",
    "langsmith_run_id": null
  },
  "interactive": {"controls": [{"id": "as_of_s", "type": "slider", "default": 7200, "recompute": true}]},
  "evidence_ids": [],
  "warnings": []
}
```

完整工件类型、`data/spec/provenance` 与 `digitized_*` 规则见 [09 View Artifact](architecture/functional/09-view-artifacts.md)；本接口是它的 HTTP 入口。

### POST /api/artifacts/{artifact_id}/recompute

**用途**：对已有的权威工件按新参数重算（如 as-of、delay、筛选或条件切换），生成新 revision；旧 revision 保留。**鉴权**：Bearer token。

**请求字段**：`expected_revision`（乐观并发，必须等于当前 revision，否则 `conflict`）和 `params`（由工件类型决定；预测图至少包含 `as_of_s`、`delay_s`、`horizon_s`、`model`）。**响应**：新 revision 摘要 + `receipt_id`；完整对象随后可由 `GET /api/artifacts/{artifact_id}?revision=<新>` 读取。

**使用案例**

```bash
curl -sS -X POST "$BASE/api/artifacts/art_piperion_fe_co_early/recompute" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"expected_revision":3,"params":{"as_of_s":9000,"delay_s":0,"horizon_s":3600,"model":"persistence"}}'
```

```json
{
  "status": "recomputed",
  "artifact_id": "art_piperion_fe_co_early",
  "revision": 4,
  "type": "chart",
  "title": "PiperION FE_CO 早期趋势预测（as-of 9000 s）",
  "data_hash": "sha256:8a7b6c5d4e3f2a1b0c9d8e7f6a5b4c3d2e1f0a9b8c7d6e5f4a3b2c1d0e9f8a7b",
  "receipt_id": "r_recompute_7d6e5f4a3b2c1d0e"
}
```

## 7. 人工复核

### POST /api/review

**用途**：人工确认/争议/拒绝 claim、citation、artifact、run、observation、表单或数字化结果；服务端写 `human_reviews` 与 `review` 回执。**鉴权**：Bearer token 且必须是人工操作员；模型、Runtime、评测 runner 不得调用。

**请求字段**：`target_type`、`target_ref`、`verdict`（`human_verified` / `disputed` / `rejected`）、`reason`（必填）、`form_json`（可选，JSON Schema 表单答案）。**响应 201**：`review_id`、目标、`reviewer`（由服务端 token 身份得到，不接受请求自报）、`verdict`、`reason`、`created_at`、`receipt_id`。

**使用案例**

```bash
curl -sS -X POST "$BASE/api/review" \
  -H "Authorization: Bearer $CO2PR_OPERATOR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "target_type": "claim",
    "target_ref": "c_s_20261231T083000_a1b2c3_01",
    "verdict": "human_verified",
    "reason": "quote supports the claim",
    "form_json": {"reviewer_note": "checked p.3"}
  }'
```

```json
{
  "review_id": "rv_20261231_01",
  "target_type": "claim",
  "target_ref": "c_s_20261231T083000_a1b2c3_01",
  "verdict": "human_verified",
  "reviewer": "researcher-a",
  "reason": "quote supports the claim",
  "created_at": "2026-12-31T08:55:00Z",
  "receipt_id": "r_review_5a4b3c2d1e0f9a8b"
}
```

重复提交不会覆盖旧复核：每次写新 `review_id`，历史可查；同一对象多次复核的争议保留。`target_type=artifact` 可带 `form_json`（确认/纠错/数字化校准）；若校准改变权威数据，应另按工件契约生成新 revision，而不是修改旧 revision。

## 8. 受控写入 CLI（数值 run/series）

### CLI `co2pr runs ingest`

**用途**：把已上传的作者表 artifact 登记为 run + 一条或多条信号序列及观测；调用 `run.ingest`，保留原值、单位、缺失、事件/删失与回执。**鉴权/边界**：本机 CLI；使用本地 OS 权限与已登记 artifact，不经过 HTTP 公开写接口，也不暴露给模型/Runtime。

**前提**：作者表已通过 `/api/uploads` 登记（`role=source_data`），得到 `sha256`；run/series 的字段、单位与映射按 `docs/api-contract.md` 的“运行 + 序列”模型。CLI 参数以 JSON spec 文件传递，便于审计与复现。**设计目标**：P7 实现；当前 `cli.py` 尚无此命令。

**使用案例**

```bash
co2pr runs ingest --spec artifacts/ingest/piperion_fe.json
```

`artifacts/ingest/piperion_fe.json`：

```json
{
  "artifact_sha256": "b7c4e2f1a9d0386c5e4f1a2b3c4d5e6f708192a3b4c5d6e7f8091a2b3c4d5e6",
  "run": {
    "run_id": "run_piperion_001",
    "study": "Weseler/PiperION",
    "doi": "10.1000/piperion",
    "device": "MEA",
    "product": "CO",
    "condition_key": "galvanostatic_100mA_cm2",
    "control": "galvanostatic",
    "group_key": "piperion-2024",
    "time_zero": "experiment_start"
  },
  "series": [
    {
      "series_id": "ser_fe",
      "signal_code": "FE_CO",
      "time_column": "time_s",
      "value_column": "FE_CO",
      "time_unit": "s",
      "input_unit": "percent",
      "canonical_unit": "fraction"
    }
  ],
  "flags": {"event_column": "event", "censored_column": "censored"}
}
```

```json
{
  "run_id": "run_piperion_001",
  "series": [
    {"series_id": "ser_fe", "observations": 120, "missing": 2}
  ],
  "receipt_id": "r_ingest_3c4d5e6f7a8b9c0d"
}
```

一次运行的多条序列可在 `series` 中追加；每条序列独立拥有时间列、值列、单位与缺失。源表头/单位歧义必须报错并挂起，不自动修数；重复导入按幂等键复用已有结果。

## 9. 兼容别名与迁移

当前 `server.py` 是 MVP，部分路径/方法与 v1 不同；P3 迁移时保留以下别名并标记弃用，P4 前端切到正式接口后移除：

| 当前实现 | v1 正式接口 | 迁移处理 |
| --- | --- | --- |
| `GET /api/status` | `GET /api/health` | 别名保留旧状态字段；UI 切到 `/api/health` |
| `GET /api/verify/{session_id}` | `POST /api/verify`（`target_type=session`） | 别名调用同一 verify 服务；新代码用 POST |
| `POST /api/upload?filename=&title=` | `POST /api/uploads` | 旧别名只支持 PDF 原始 body；新上传支持 multipart 与角色 |
| `GET /api/sources`（`{sources:[...]}`） | `GET /api/sources` | 保留 `sources` 键，增加 `next_cursor`，向后兼容 |
| `GET /api/session/<id>`、`/api/trace/<id>`、`/api/source/<id>`、`/api/ask`、`/pdf/<sha>` | 同名 v1 路径 | 字段只增；现有 UI 可逐步切换 |

`/api/runs*`、`/api/artifacts*`、`/api/review`、`/api/jobs*` 为新增接口；当前 `server.py` 未实现。迁移期间兼容别名不列入正式契约；OpenAPI 中可标 `deprecated: true`，测试覆盖新旧路径并在 P4 前端迁移完成后删除别名。后置接口保持完整契约，不因首期实现范围而删除使用案例。

## 10. 实现与验收衔接

1. **P0**：冻结 Pydantic/OpenAPI 接口形状并导出 `contracts/openapi.json`；用契约测试验证请求/响应模型与错误信封。首期与后置接口都在总览中标注实施阶段；数值 schema 仍待 P7 数据契约定稿。
2. **P3**：FastAPI 迁移（替代当前标准库 server），实现 `/api/ask`（文献路径）、`/api/session/{id}`、`/api/health`、`/api/sources*`、`/pdf/{sha}`、`/api/uploads`、`/api/jobs/{job_id}`；统一鉴权与错误；保留兼容别名；生成 OpenAPI。
3. **P4**：实现 `/api/trace`、`/api/verify`、`/api/review`（人工鉴权）与前端集成；完成 10 场景文献 UAT；前端切到 v1 正式接口后移除兼容别名。
4. **P5–P6**：用首期接口完成文献 sealed 评测与首期交付验收；首期 API/OpenAPI 与实现一致。
5. **P7**：实现 `/api/runs*` 读取、`/api/ask` 的 numeric 上下文、`/api/artifacts*`、`/recompute`、`co2pr runs ingest` CLI 与数值对象的人工复核；使用 P3 已提供的上传/作业接口；按 P7 冻结的 run+series 数据契约同步 schema/OpenAPI/资格字段。
6. **P8**：完成数值与最终 sealed、全系统最终验收；最终交付版本与 API 契约、OpenAPI 和 sealed 候选一致。
7. 本文件的每个接口都必须有契约测试与可运行示例；`docs/api-contract.md` 与生成后的 OpenAPI 不一致时先修文档与模型，不得只改实现。

