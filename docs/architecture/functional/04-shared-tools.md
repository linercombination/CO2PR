# 功能架构 04：共用的本地工具

日期：2026-12-31  
定位：**最终目标方案**——LangGraph 节点只通过统一工具契约访问数据与确定性计算；功能不直接摸库，工具不调用 LLM、不读评测真值。当前 v0.1 只有函数级能力，统一 Dispatcher、`tool_calls` 与工具级回执尚未实现，见 [../../status.md](../../status.md)。  
关联：[03 Runtime 与会话](03-runtime-session.md)、[05 数值分析](05-numeric-analysis.md)、[06 寻踪、回执与核验](06-provenance-receipts.md)、[08 数据与契约](08-data-and-contracts.md)、[10 RAG / 检索问答](10-rag-pipeline.md)；整体位置见 [../overall.md](../overall.md)。

## 1. 定位与边界

- **唯一数据通道**：LangGraph 的 tool nodes 只向 Dispatcher 提交 `tool + arguments`；功能节点不得直接执行 SQL、拼接文件路径、读取 Zotero/原件或调用生成模型。来源、解析、证据、运行、工件、复核都经工具读写。
- **工具负责**：读写项目 SQLite；只读原件与 Zotero 路径；确定性检索/融合/重排/数值计算/评分；生成 `evidence_span`、运行结果与 `output_artifacts` 引用；写 `tool_calls` 与 `receipts`。
- **工具不负责**：意图理解、问题改写、证据策略、答案措辞、图表注释与语义判断。这些由 Runtime 节点或模型网关承担；工具内部不调用 DeepSeek，也不做“让模型挑证据/算数值”的事。
- **明确不开放**：任意 SQL、任意路径或 URL、shell、网络抓取、评测真值与评分答案。`evals/sealed` 对运行时、检索、模型与所有工具不可达（[07](07-evaluation.md)）。
- **确定性与可审计**：同一工具版本、同一输入与同一数据快照应得到同一结果；每次调用留 `tool_calls` 与回执，结果带 evidence/artifacts/provenance。

![工具在功能架构中的位置](../diagrams/functions.png)

```mermaid
flowchart LR
  subgraph RT["LangGraph Runtime 节点"]
    PLAN["plan_query / route"]
    LIT["literature 检索与证据节点"]
    NUM["numeric 数值节点"]
    ART["artifact / verify / review 节点"]
  end
  subgraph DISP["Dispatcher（共用）"]
    REG["注册表<br/>name@version · Pydantic/JSON Schema · allowlist"]
    GATE["预算 · 超时 · 幂等键 · 回执"]
    EXE["执行与 provenance 组装"]
  end
  subgraph TOOLS["工具（确定性，不调用 LLM）"]
    T1["source.* · parse.* · evidence.*"]
    T2["provenance.* · receipt.get"]
    T3["run.* · forecast.* · compare.*"]
    T4["artifact.* · review.* · mineru.parse"]
  end
  DB[("SQLite 项目库")]
  FS["原件文件系统<br/>Zotero 只读 · data/sources 副本"]
  SEALED["evals/sealed<br/>运行时不可达"]
  PLAN --> LIT --> DISP
  NUM --> DISP
  ART --> DISP
  DISP --> T1 & T2 & T3 & T4
  T1 --> DB
  T1 --> FS
  T2 --> DB
  T3 --> DB
  T4 --> DB
  DISP -.->|禁止| SEALED
```

## 2. 工具契约

### 2.1 请求与响应 envelope

请求字段：

| 字段 | 含义 | 约束 |
| --- | --- | --- |
| `tool` / `version` | 工具名与语义化版本 | 由节点代码/配置固定，执行时不用“latest” |
| `call_id` | 本次调用 ID | 每次调用唯一；写入 `tool_calls` |
| `session_id` / `node` | 会话与发起节点 | 用于 allowlist、预算与回执归属 |
| `arguments` | 工具参数 | Pydantic 模型定义，注册时导出 JSON Schema |
| `budget` | 本次预算 | 超时、最大返回量/证据数/行数等；受会话总预算约束 |
| `idempotency_key` | 幂等键 | 写工具必填；读工具可省略 |
| `actor` | 调用主体 | `runtime` / `human`；人工复核类工具只接受 `human` |

响应统一为 envelope：

```json
{
  "status": "ok",
  "result": {"candidate_count": 132, "evidence": [{"evidence_id": "ev_...", "chunk_uid": "...", "page": 8}]},
  "evidence": [{"evidence_id": "ev_...", "parse_id": "p_...", "sha256": "...", "quote_sha256": "..."}],
  "artifacts": [],
  "provenance": {
    "tool": "evidence.search",
    "tool_version": "1.0.0",
    "params": {"scope": "core", "top_k": 100, "rrf_k": 60, "mmr_lambda": 0.7},
    "inputs_sha256": "...",
    "versions": {"bm25": "...", "bge_m3": "...", "faiss": "...", "reranker": "..."}
  },
  "warnings": [],
  "error": null,
  "receipt_id": "r_...",
  "tool_call_id": "tc_...",
  "duration_ms": 1830
}
```

- `result` 只放业务数据；证据锚点、输出工件与出处分别放 `evidence`/`artifacts`/`provenance`，便于统一校验与持久化。
- `provenance` 必填：工具名/版本、规范化参数与参数哈希、输入哈希、相关解析/索引/模型版本。数值工具还必须带 `run_id`、`as_of`、`delay`、模型/版本、`input_hash`、`data_hash`；工件还必须带 `data_hash`、来源工具与 `run_ids`（图表另记 `flint_version`）。provenance 由执行器生成，节点不得伪造。
- `status` 只有 `ok` / `error`；降级执行（例如 dense 分支不可用）必须置 `warnings` 并在 provenance 记录 `degraded=true`，不得把降级写成完整成功。
- 错误时 `result` 不返回半成品；`error` 为 `{code, message, details, retryable}`；仍写回执与 `tool_calls`。

### 2.2 注册、版本与 Schema

- 注册表条目固定包含：`name`、`version`、说明、输入 Pydantic 模型、输出模型、允许调用的节点、默认超时与预算键、幂等性、写入表、必须返回的 evidence/provenance 字段、回执类型。
- 输入用 Pydantic 定义并在注册时导出 JSON Schema；Dispatcher 先做 allowlist，再做 Schema 校验，再做预算/超时检查，最后执行。校验失败不进入业务逻辑。
- 版本遵循语义化版本；破坏性契约变更升主版本，并同步更新 [08](08-data-and-contracts.md) 与 [decisions](../../decisions.md)。回执记录实际执行的工具版本，便于历史重放。
- 工具返回的 evidence_id/run_id/artifact_id 只能由工具生成；节点与模型只能引用已有 ID，不能编造。

### 2.3 确定性、幂等与预算

- **确定性**：结果排序用稳定键（分数、ID、物理行）；浮点序列化规范化；结果负载不含当前时间、随机数或请求 ID。`bge-m3`、`bge-reranker-v2-m3`、`Chronos` 等属于固定模型推理而非生成式 LLM 决策，其版本、权重哈希、设备与随机种子必须固定并写入 provenance/回执；若硬件导致不可复现，必须显式声明并另做复现性核验。
- **幂等**：`idempotency_key = hash(tool, version, canonical(arguments), inputs_sha256)`。写工具（`run.ingest`、`artifact.create`、`review.create`、`mineru.parse`）重复提交同一幂等键时复用已有结果与 ID，不产生重复行；同一 SHA 的重复导入/重复解析按版本幂等。幂等键冲突（同键不同参数）返回 `conflict`。
- **预算/超时**：会话级预算由 Runtime（[03](03-runtime-session.md)）持有，工具级预算由 Dispatcher 再校验；超时或超限返回 `timeout`/`budget_exceeded`，不得把部分结果当成功返回。重解析、批量核验等长任务以作业方式提交与轮询，不阻塞问答主链。
- **默认上限（可配置，最终值入回执）**：`evidence.search` 20 s、BM25 与 dense 各 top 100、总证据 ≤8、每篇 ≤3；`provenance.verify` 120 s；`run.query` 5 s；`forecast.trend` 60 s；`compare.conditions` 30 s；`artifact.export` 30 s；`mineru.parse` 提交 5 s、作业异步；导入/解析作业 60 s 起，可续等。

### 2.4 allowlist（按节点固定，模型不可改）

| 节点/入口 | 允许工具 | 说明 |
| --- | --- | --- |
| `plan_query` | 无 | 只做规则/LLM 规划，不访问库、不调工具 |
| `literature` 检索/重排/扩窗 | `evidence.search`、`evidence.read`、`evidence.excerpt`、`evidence.span` | 混合检索、扩窗、精确摘录与 span 落表 |
| `synthesize` / `synthesize_evidence` | 无（模型网关不是工具） | 模型只读 Runtime 组装的证据窗口；工具不在生成过程中被模型调用 |
| `validate_citations` | `provenance.trace`、`provenance.verify` | 校验 claim/evidence_id/quote/parse/sha |
| `numeric` 预测/比较 | `run.query`、`forecast.trend`、`compare.conditions`、`artifact.create` | 数值由工具产出，模型不参与计算 |
| `numeric` 显式事后评分 | `forecast.score` | 仅由用户显式评分请求或评测入口触发，不在普通预测路径中 |
| `artifact` / `verify` | `artifact.create`、`artifact.validate`、`artifact.export`、`provenance.verify`、`receipt.get` | 生成、校验、导出与回执查询 |
| `metadata` | `source.list`、`source.get`、`artifact.get`、`parse.get_units`、`parse.get_page`、`provenance.trace` | 范围/来源/解析/出处查询 |
| 导入/解析作业 | `source.list`、`source.get`、`artifact.get`、`mineru.parse`、`run.ingest`、`review.get` | 只读原件、版本化解析、运行入库；不在问答主链中自动触发 |
| 人工复核入口（`/api/review`、CLI） | `review.create`、`review.get` | 必须 `actor=human`，模型与 Runtime 不得自动通过 |

评测真值/评分答案没有工具；不存在 `eval.*` 或读取 sealed 的注册项。任何节点都无法通过 Dispatcher 访问 `evals/sealed`。

### 2.5 回执与 `tool_calls`

- 每次调用（含失败）写一行 `tool_calls`：`call_id`、`session_id`、`step`、`tool`、`tool_version`、`args_json`、`status`、`error_code`、`result_ref`、`receipt_id`、`duration_ms`、`created_at`（表结构以 [08](08-data-and-contracts.md) 为准；`args_sha` 与 `idempotency_key` 存回执 payload，不单列）。
- 每次调用同时写 `receipts`（见 [06](06-provenance-receipts.md)）：普通工具 `kind=tool`（payload 记工具/版本、参数哈希、输入/结果哈希、状态、`warnings`、错误码、耗时、幂等键）；`provenance.verify` 写 `kind=verify`，`mineru.parse` 写 `kind=parse`，领域动作另写 `forecast`/`compare`/`score`/`artifact`/`export`/`review` 等回执。回执列与 payload 字段以 [08](08-data-and-contracts.md) 为准。
- 回执追加写、不改写；业务写入与回执在同一事务或可恢复的作业中完成；失败调用也留痕。回执字段与哈希契约以 [06](06-provenance-receipts.md) 与 [08](08-data-and-contracts.md) 为准。

## 3. 工具目录

### 3.1 来源与解析

| 工具 | 作用 | 主要输入 → 输出 | 读/写与回执 |
| --- | --- | --- | --- |
| `source.list` | 来源列表/筛选 | `{scope?, decision?, role?, year?, venue?, has_doi?, parse_status?, limit, cursor}` → 来源摘要列表、总数 | 只读；`tool_calls` |
| `source.get` | 单篇来源详情 | `{source_id}` → metadata、decision/reason/tags、artifacts、解析版本与状态 | 只读 |
| `artifact.get` | 原件/资产登记查询 | `{sha256}` → role/version/license/source 链接、storage 句柄、解析版本；不向节点暴露任意路径 | 只读 |
| `parse.get_units` | 结构单元读取 | `{parse_id, page?, section_path?, unit_type?, limit?}` → `parse_units`（`unit_id`、类型、bbox、section_path、文本/表格单元格） | 只读 |
| `parse.get_page` | 页文本/质量读取 | `{parse_id, page}` → 页文本、低文本/OCR 标记、覆盖与 warnings；Poppler 回退页同接口 | 只读 |
| `mineru.parse`（请求） | 提交解析作业 | `{sha256, parser_config?, fallback?}` → `{job_id, parse_id?, status}`；MinerU 主解析，失败/低文本按配置回退 Poppler | 异步写新 `parse_versions`/`parse_units`/`chunks`；只新增版本，不改旧版本；回执 `parse` |

### 3.2 检索与证据

| 工具 | 作用 | 主要输入 → 输出 | 读/写与回执 |
| --- | --- | --- | --- |
| `evidence.search` | 确定性混合检索 | `{queries[], scope, filters, top_k?, max_evidence?}`（查询由 `plan_query` 产生）→ 排序证据列表（`evidence_id`、`chunk_uid`、`page`、`quote`、span、各环节分数、过滤统计、候选数） | 读索引；写 `retrieval_log`、`evidence_span`、回执 `tool` |
| `evidence.read` | 按 evidence/chunk 扩窗 | `{evidence_id? 或 chunk_uid?, window}` → 父块/同章节/同页邻块上下文与来源定位 | 只读 |
| `evidence.excerpt` | 句界对齐摘录 | `{chunk_uid? 或 evidence_id?, terms?, max_chars}` → 精确 quote、`char_start/char_end`、`quote_sha256` | 只读；确定性 |
| `evidence.span` | 创建/解析证据锚点 | `{parse_id, page, char_start, char_end, bbox?, quote?}` 或 `{evidence_id}` → `evidence_span`（quote 必须是原文精确子串） | 写新 `evidence_span`；按内容幂等 |

`evidence.search` 内部按 [10](10-rag-pipeline.md) 执行 metadata filter、FTS5/BM25 top 100、bge-m3/FAISS dense top 100、RRF(k=60)、bge-reranker-v2-m3 top 40、去重/每篇 ≤3/MMR(λ=0.7)/多篇覆盖、父块/章节/页扩窗与 evidence_span 组装。它不调用 DeepSeek，也不接收模型自由生成的工具调用；是否检索、检索什么由 Runtime 节点与 query plan 决定。

### 3.3 寻踪、核验与回执

| 工具 | 作用 | 主要输入 → 输出 | 读/写与回执 |
| --- | --- | --- | --- |
| `provenance.trace` | 出处链 | `{claim_id? 或 citation_id? 或 session_id? 或 artifact_id?}` → 链上各节点（claim→citation→evidence_span→chunk→parse_unit→parse_version→artifact SHA→source；工件→run→observation→source） | 只读 |
| `provenance.verify` | 分层核验 | `{target_type, target_ref, levels?}` → 分维度报告（完整性/源匹配/定位/解释/人工复核，或数值的可见性/复现性/评分），issues 与 warnings | 读原件/DB；写 `verify` 回执；不删除、不改写原记录 |
| `receipt.get` | 回执查询 | `{receipt_id}` 或 `{kind, subject}` → payload、`payload_sha256`、状态、`warnings`、`langsmith_run_id` | 只读 |

### 3.4 运行、预测、比较与评分

| 工具 | 作用 | 主要输入 → 输出 | 读/写与回执 |
| --- | --- | --- | --- |
| `run.ingest` | 作者原表入库 | `{artifact_sha256, run_id, study/doi, condition/device/product/material, columns, raw/canonical units, event/censoring 声明}` → `science_run`/`science_source`/`science_observation`、行数/缺失数 | 写；显式单位映射；原值不改；缺失不补；同幂等键复用；回执 `tool`（`payload.tool=run.ingest`） |
| `run.read` | 逐行/区间读取 | `{run_id, physical_row_range? 或 t_range?}` → 原值、规范值、单位、缺失、事件、删失、来源定位 | 只读；用于审计与复核 |
| `run.query` | 按可见性读取 | `{run_ids[], as_of, delay, window?}` → 仅 `t ≤ as_of − delay` 的观测、截止时刻、行数、`input_hash`、可用协变量 | 只读；`as_of`/`delay` 必填；`input_hash` 入回执 |
| `forecast.trend` | 趋势预测 | `{run_id, as_of, delay, horizon, model, params}` → 预测点、可选区间、目标时刻、`as_of`/`delay`/模型/版本/参数/`data_hash`/状态 | 不读未来/真值；写 `forecast` 回执；结果交 `artifact.create` 成 View Artifact |
| `compare.conditions` | 同窗条件比较 | `{run_ids[], window, as_of, delay, condition_fields[]}` → 逐运行覆盖/采样/缺失/均值/变化与差异、可比性提示 | 不排名、不因果；写 `compare` 回执与 table artifact |
| `forecast.score` | 显式事后评分 | `{prediction_ref, metrics[], truth_window}` → 配对实际值、指标、分母/排除数、分 horizon/run 结果 | 只有显式事后入口；读取目标窗观测；写 `score` 回执；不在普通预测路径 |

### 3.5 工件与人工复核

| 工具 | 作用 | 主要输入 → 输出 | 读/写与回执 |
| --- | --- | --- | --- |
| `artifact.create` | 生成 View Artifact | `{type, schema_version, title, data_ref? 或 data, spec, provenance, interactive, run_ids?}` → `artifact_id`、`data_hash`、落库 `output_artifacts` | 写；`data` 必须来自工具结果并校验哈希；LLM 只可提供 `spec`/注释；回执 `artifact` |
| `artifact.validate` | 校验工件 | `{artifact_id}` 或完整 payload → schema、`data_hash`、provenance 完整性、版本一致性 | 只读；可写验证结果到回执 |
| `artifact.export` | 导出 | `{artifact_id, format (png/svg/csv/json)}` → 导出文件、provenance/manifest、字节哈希 | 写文件；写 `export` 回执；保留 Flint/渲染器版本 |
| `review.create` | 人工复核写入 | `{target_type, target_ref, verdict, reason, reviewer, form_json}` → `review_id`、`human_reviews` | 仅 `actor=human`；追加写；写 `review` 回执 |
| `review.get` | 复核历史 | `{target_type, target_ref}` → 复核记录（含冲突历史） | 只读 |

> 评测真值、评分答案、sealed 标注不属于任何工具。`forecast.score` 只对项目中已入库的观测做显式事后配对；最终 sealed 测试由本地评测 runner 在运行时之外读取导出的预测与封存真值（[07](07-evaluation.md)），不经过本 Dispatcher。

## 4. 调用流

```mermaid
flowchart TD
  N["LangGraph 节点<br/>确定 tool + arguments"] --> A{"allowlist<br/>节点/主体允许?"}
  A -->|否| E1["error: not_allowed"]
  A -->|是| S["Pydantic / JSON Schema 校验"]
  S -->|失败| E2["error: invalid_request"]
  S --> B{"预算 / 超时 / 幂等键"}
  B -->|超限| E3["error: budget_exceeded / timeout"]
  B --> X["执行：SQLite 读写 · 原件只读 · 确定性计算"]
  X --> OK{"成功?"}
  OK -->|否| ER["错误枚举 + warnings"]
  OK -->|是| ASM["组装 result / evidence / artifacts / provenance"]
  ER --> LOG["写 tool_calls + receipts"]
  ASM --> LOG
  E1 --> LOG
  E2 --> LOG
  E3 --> LOG
  LOG --> RET["返回 envelope + receipt_id"]
```

1. Runtime 节点根据显式意图/状态决定工具与参数；工具选择由代码与 allowlist 固定，模型不参与选工具。
2. Dispatcher 先做 allowlist（节点/主体/会话）与 Schema 校验，再检查预算、超时与幂等键；拒绝也写回执。
3. 工具执行：只读所需表/原件，或做确定性计算；写工具在事务内写业务行、`tool_calls` 与回执。
4. 执行器校验工具返回的 evidence/artifacts/provenance 是否齐全、哈希是否可计算；缺失则返回 `invalid_request`/`internal_error`，不向上返回不完整结果。
5. 节点只拿到 `result` 与引用的 ID；持久化节点再把 claims/citations/artifacts 写入项目库，证据必须在给定集合内。
6. 失败时返回 `status=error`；Runtime 按 [03](03-runtime-session.md) 转为 abstain、回退 evidence 或显式 note，不静默换源。

## 5. 关键约束

1. **模型不选工具、不选证据、不算数值**：工具 allowlist 与调用顺序由 LangGraph 节点固定；LLM 无函数调用权限。`plan_query` 只产出查询/子查询，`synthesize` 只能引用给定 `evidence_id`；数值、比较、评分全部由 `run.*`/`forecast.*`/`compare.*` 产出。DeepSeek 不参与数值链路。
2. **`run.query` 必须带 `as_of` 与 `delay`**，只返回 `t ≤ as_of − delay` 的观测；预测窗口与评分窗口分离；只有显式 `forecast.score` 能读目标窗观测；归一化/插补/缩放只用截止前可见历史拟合；协变量必须截止时可知（[05](05-numeric-analysis.md)）。
3. **不读未来/真值**：工具不读 `evals/sealed`；不存在评测真值工具；LangSmith 只做观测/开发集关联，不作事实源；最终测试只在本地 sealed runner 中进行。
4. **原件只读**：Zotero 库以只读方式访问，原始 PDF/SI/源表不改、不删；上传才复制到 `data/sources/<sha>.pdf`；原始 PDF 不入 BLOB；存储句柄只能由 `artifact.get` 给出，参数中的路径不生效。
5. **工件数据由确定性工具产出**：`artifact.create` 拒绝与工具结果哈希不一致的 `data`；LLM 只写 `chart_spec`/标题/注释；as-of/筛选等改变权威数值的交互必须回调后端重算（[09](09-view-artifacts.md)）。
6. **无网络**：工具默认不做网络访问；Zotero 本地只读、MinerU 本地子进程、模型权重预置。唯一的显式外部调用是模型网关（DeepSeek query planning/synthesis），它不属于工具且可关闭。任何新增外部适配器必须登记 allowlist、记录版本与回执。
7. **证据强绑定**：claims 只接受给定 `evidence_id`；无效引用丢弃，无有效 claim 回退/abstain；quote 必须是原文精确子串；不引用外部知识、不普适化。
8. **回执/版本不可变**：`tool_calls` 与 `receipts` 追加写；工具版本、解析版本、模型版本、参数、输入/结果哈希全部入回执；不静默改版本或换源。
9. **scope/过滤受限**：`scope` 只接受 `all/core/topic/method/background/source:<id>`；`role/decision/year/venue/section_type/ocr` 过滤在召回前生效并写入 trace/回执；默认排除 `exclude/pending`；SI 单独可控。

## 6. 错误与失败语义

| 错误码 | 含义 | 触发示例 | Runtime 处理 | 可重试 |
| --- | --- | --- | --- | --- |
| `invalid_request` | 参数/Schema 不合法 | 缺 `as_of`、非法 scope、未知过滤字段 | 修正输入或放弃 | 否 |
| `not_allowed` | allowlist/主体/范围拒绝 | 模型节点调 `forecast.score`、非人工调 `review.create` | 记录并拒绝 | 否 |
| `not_found` | ID/对象不存在 | source/run/receipt 不存在；sealed 也统一返回不存在 | 标记缺失；不推断 | 否 |
| `insufficient_evidence` | 检索零命中或证据全部无效 | 零命中、quote 校验失败 | abstain/note；不声称文献不存在 | 否 |
| `insufficient_data` | 历史点/跨度不足 | 可见点少于最小值、horizon 超出 | abstain；不硬预测 | 否 |
| `source_unavailable` | 原件/存储不可读 | Zotero 路径不可达、上传副本丢失 | 显式失败；不换源 | 仅瞬时 I/O 可重试 |
| `hash_mismatch` | SHA/内容哈希不符 | 原件被改、回执 payload 与哈希不符 | verify 失败；不自动删除/修复 | 否 |
| `parse_mismatch` | 解析版本/定位缺失 | `parse_id` 缺失、页面/单元越界 | 标记 warning/失败；不静默换版本 | 否 |
| `budget_exceeded` | 超会话/工具预算 | 子查询/候选/证据超限 | 停止并记录；降级到已有证据或 abstain | 否 |
| `timeout` | 单次调用超时 | 检索/模型/导出超时 | 记录；可幂等重试；长任务轮询作业 | 是（幂等/只读且预算允许） |
| `conflict` | 幂等键冲突或唯一约束冲突 | 同键不同参数、重复运行身份 | 显式冲突；人工裁决 | 否 |
| `dependency_unavailable` | 索引/模型/解析依赖不可用 | FAISS/reranker/MinerU 不可用 | 显式降级（如仅 BM25 + warning）或失败；不得假装完整 | 是（预算内） |
| `internal_error` | 未预期错误 | 代码/数据异常 | 记录完整回执；不伪造结果 | 否 |

失败语义补充：

- 失败必须显式：错误码 + message + warnings 写入 `tool_calls`/回执；业务行不写或保持原状；不把异常吞成空列表。
- 降级必须可见：dense 不可用时可只用 BM25，但 `degraded=true`、warning 与 note 必须出现；数值模型不可用时回退到已列基线并注明，不混为同一模型结果。
- verify 失败不自动删除 claim/citation/artifact；保留证据供审计，标记失败并允许人工复核（[06](06-provenance-receipts.md)）。
- 未命中不等于不存在；工具只报告“当前范围/索引未命中”，不推断文献或数据不存在。
- 写工具失败后重试先查幂等键（回执 payload 的 `idempotency_key`）与 `tool_calls`，避免重复入库；长任务用作业 ID 查询，不重复提交。

## 7. 扩展清单

新增工具必须同时完成：

1. 在对应功能文档写清职责、输入/输出、失败模式、证据/出处要求，并更新整体/功能图（[../overall.md](../overall.md)、[../README.md](../README.md)）。
2. 注册 name@version、输入 Pydantic/JSON Schema、allowlist、默认超时/预算、幂等策略、写入表与回执类型。
3. 确定性实现：不调用 LLM、不做隐藏网络、不读 sealed、不改原件/Zotero；返回 evidence/artifacts/provenance 与统一错误码。
4. 在 [06](06-provenance-receipts.md) 与 [08](08-data-and-contracts.md) 补齐回执/表/字段契约；若为破坏性变更同步 [decisions](../../decisions.md)。
5. 写契约测试、失败路径测试、allowlist 测试、幂等/并发测试与篡改检测测试；用真实样本单独验证并记录，不混入离线单测基线。
6. 确认 Runtime 节点只通过 Dispatcher 调用；禁止功能模块互相直接 import 绕过契约。

## 8. 与其他文档的关系

- 调用方与预算：[03 Runtime 与会话](03-runtime-session.md)；RAG 使用 `evidence.*` 与混合检索参数：[10 RAG](10-rag-pipeline.md)。
- 证据链/回执/核验：[06 寻踪、回执与核验](06-provenance-receipts.md)；表与字段：[08 数据与契约](08-data-and-contracts.md)。
- 数值工具语义与防泄漏：[05 数值分析](05-numeric-analysis.md)；工件与交互：[09 View Artifact](09-view-artifacts.md)；评测隔离：[07 独立评测](07-evaluation.md)。

## 9. 当前状态（v0.1）

| 能力 | 当前 v0.1 |
| --- | --- |
| 函数级能力 | `retrieval.search`（FTS5/BM25 + 别名/确定性重排）、`textnorm.best_excerpt`、`qa.ask`（证据摘录/可选 DeepSeek/claims 校验/失败回退）、`provenance.trace_session`/`verify_session`、`ingest.import_zotero`/`add_pdf`、`parse.ensure_parsed` |
| 工具契约 | 未实现：无统一注册表/Dispatcher、无 Pydantic envelope/JSON Schema、无 allowlist/预算/超时/幂等键、无统一错误码 |
| 回执与记录 | 仅 `source_import` 与 `ask` 回执；无 `tool_calls`、无工具级回执，无 `parse`/`verify`/`forecast`/`compare`/`score`/`artifact`/`export`/`review` 回执 |
| 工具目录 | 仅文献函数可用；`source.*`/`parse.*`/`evidence.*` 未独立成工具；`run.*`/`forecast.*`/`compare.*`/`artifact.*`/`review.*`/`mineru.parse` 未实现 |

当前实现与目标差距、验收条件见 [../../status.md](../../status.md)。本仓库不把上述函数描述为已经具备通用工具契约。