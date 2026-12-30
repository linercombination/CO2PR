# 功能架构 06：寻踪、回执与核验

日期：2026-12-31  
定位：**最终目标方案**——本地项目 SQLite、原件、证据链与回执是权威；LangSmith 只做旁路 trace 关联。核验按维度分层报告，不混为一个“已验证”。当前 v0.1 已实现文献 `trace`/`verify` 与 `source_import`/`ask` 回执；目标链上的 `evidence_span`/`parse_units`/bbox、`tool_calls`、`human_reviews`、LangSmith run id 与数值/工件回执尚未实现，见 [../../status.md](../../status.md)。  
关联：[02 文献解析与证据](02-literature-evidence.md)、[04 共用工具](04-shared-tools.md)、[05 数值分析](05-numeric-analysis.md)、[07 独立评测](07-evaluation.md)、[08 数据与契约](08-data-and-contracts.md)、[09 View Artifact](09-view-artifacts.md)、[10 RAG](10-rag-pipeline.md)；整体位置见 [../overall.md](../overall.md)。

## 1. 目标与边界

每一个结果——答案、claim、预测、比较、评分、工件、导出——都应能回答：

1. **来自什么原件？** 原件 SHA-256、角色/版本/许可、来源与 Zotero 键/物理定位；
2. **经过了什么处理？** 解析器/版本/配置、分块与摘录、工具/模型/提示版本、as-of/delay 与评分参数；
3. **能否重放/复核？** 版本固定、回执、重算哈希、重读/重抽页、重算数值、核对导出；
4. **有哪些限制与未核项？** 低文本页、OCR、版本漂移、越界引用、解释未核、人工争议。

边界：

- **本地为权威**：`receipts`、证据链、`sessions/claims/citations`、`science_*`、`output_artifacts` 与原始文件是事实源；LangSmith trace 只是旁路关联，不能替代回执，也不作为证据。
- **分层核验**：完整性、源匹配、定位、解释、人工复核是不同维度；`verify` 通过只证明其覆盖的维度，不等于“结论语义正确”或“作者结论正确”。
- **证据可回查**：claim 必须绑定 `evidence_id`/citation；citation 回查 `evidence_span → chunk/parse_unit → parse_version → artifact SHA → source`；无有效证据只能 unsupported/abstain。
- **失败不删除**：verify 失败不自动删除 claim/citation/artifact；保留现场、标记问题、允许人工复核与追加新记录。
- **不做**：不把 LangSmith 当事实源、不把自动字符串命中当语义验证、不把人工复核当真值、不引入区块链/外部公证。

![文献证据链与回执](../diagrams/literature-evidence.png)

## 2. 两类出处链

### 2.1 文献链

文本链：

`claim → citation → evidence_span → chunk → parse_unit → parse_version → artifact.sha256 → source`

```mermaid
flowchart TD
  SES["sessions<br/>session_id · question · scope · mode"] --> CL["claims<br/>claim_id · text · verification"]
  CL --> CIT["citations<br/>citation_id · claim_id · evidence_id"]
  CIT --> EV["evidence_span<br/>evidence_id · parse_id · page · char/bbox · quote · quote_sha256"]
  EV --> CH["chunks<br/>chunk_uid · parse_id · page · char span · 文本"]
  CH --> PU["parse_units<br/>unit_id · type · section_path · bbox · text/table cells"]
  EV --> PU
  PU --> PV["parse_versions<br/>parse_id · parser/version · config_hash · status · OCR/覆盖"]
  CH --> PV
  PV --> ART["artifacts<br/>sha256 · role · version · license · source"]
  ART --> AS["artifact_source<br/>来源/角色/版本"]
  AS --> SRC["sources<br/>source_id · DOI · Zotero item/attachment"]
  CL --> RCP["receipts<br/>ask · tool · verify · artifact · review"]
  ART --> RCP
```

- `sessions` 固定问题、范围、模式与状态；`claims` 只保存有有效引用的声明；`citations` 绑定 `claim_id` 与 `evidence_id`。
- `evidence_span` 是精确锚点：`evidence_id`、`parse_id`、`chunk_uid`、`unit_id`、`page`、`char_start/char_end`、`bbox`、`quote`、`quote_sha256`、`sha256`。`quote` 必须是解析文本与所在页文本的精确子串；跨 unit/跨页拆成多条，不拼假引用。
- `chunks` 是检索/扩窗单元，`parse_units` 是结构单元（`section/paragraph/table/table_cell/figure_caption/equation`）；一个 chunk 可覆盖多个 unit，`evidence_span` 固定到具体 unit 与 bbox；Poppler 回退时用 `pages` + 字符区间定位。
- `parse_versions` 固定解析器、版本、配置哈希、状态、低文本页、OCR 标记与覆盖率；`artifacts.sha256` 指向原件字节；`artifact_source`/`sources` 指向 Zotero 只读路径/上传副本、附件键、record_id 与 DOI。
- 重解析只新增 `parse_version`；旧 citation 永不迁移到新解析；重问产生新 `session`。

### 2.2 数值与工件链

文本链：

`output_artifact → provenance{run_ids, params, as_of/delay, data_hash} → science_run → science_observation / science_source / artifacts.sha256 → source`；同时 `tool_call → receipt`，`output_artifact.provenance.receipt_id` 指向对应回执。

```mermaid
flowchart TD
  TC["tool_calls<br/>call_id · tool/version · args_json · receipt_id · status"] --> RCP["receipts<br/>tool · parse · verify · forecast · compare · score · artifact · export · review"]
  RCP --> OA["output_artifacts<br/>artifact_id · type · data · spec · provenance"]
  OA --> PROV["provenance<br/>tool · run_ids · params · as_of/delay · input_hash · data_hash · flint_version"]
  PROV --> SR["science_run<br/>run_id · study/condition · artifact_sha256 · units"]
  SR --> SO["science_observation<br/>run_id · physical_row · t · raw_value/value · missing · event/censored"]
  SR --> SS["science_source<br/>locator · sheet/row/column"]
  SO --> SS
  SS --> ART["artifacts<br/>原件 SHA-256"]
  ART --> SRC["sources"]
  OA --> HR["human_reviews<br/>review_id · target · verdict · reviewer/time"]
  RCP -.->|langsmith_run_id| LS["LangSmith trace<br/>仅关联/观测"]
```

- 预测/比较/评分结果以 `output_artifacts`（`data` + `spec` + `provenance`）和 `receipts`（`forecast`/`compare`/`score`）落盘，不另设结果表；`artifact_id` 与 `data_hash` 固定数据与出处。
- `tool_calls` 记录每次工具调用的 `args_json`、状态、结果引用与 `receipt_id`；参数哈希 `args_sha` 与幂等键存回执 payload（[08](08-data-and-contracts.md)）。`receipt_id` 或 `tool_call_id` 写入 `output_artifacts.provenance` 或回执 payload，形成“工具调用→回执→工件”的可查链。
- `science_run` → `science_source` 保留原表位置与单位换算；`science_observation` 保留物理行、原值、规范值、缺失、事件与删失；评分回执单独记录目标窗、配对与分母。数值链详见 [05](05-numeric-analysis.md)。
- 工件中的 `spec`/注释若由 LLM 生成，必须记录 `spec_source` 与模型/提示版本，且 `data` 仍只能来自确定性工具；`data_hash` 不覆盖展示性 spec/主题。

## 3. ID、版本与哈希契约

| 标识 | 生成规则 | 稳定性/用途 |
| --- | --- | --- |
| `artifact.sha256` | 原件字节 SHA-256 | 字节变则变；同一字节永远同一 ID；原件与上传副本共用 |
| `source_id` | 由 record_id/Zotero item 稳定映射；DOI 不是主键 | 同一来源不自动改键；缺失 DOI 不猜 |
| `parse_id` | `p_` + hash(`sha256`, `parser`, `parser_version`, `config_hash`) | 同配置幂等；新解析器/配置新增版本；旧版本与旧引用保留 |
| `unit_id` | `u_` + hash(`parse_id`, `page`, `ordinal`, 类型, `bbox`/字符区间) | 解析版本内稳定；删旧版本前须确认无引用 |
| `chunk_uid` | 块级定位（sha 前缀/页/字符区间），受 `parse_id` 作用域约束 | 同一解析版本内稳定；`evidence_span` 同时固定 `parse_id`，重解析不改旧引用 |
| `evidence_id` | `ev_` + hash(`parse_id`, `chunk_uid`, `unit_id`, `page`, `char_start`, `char_end`, `quote_sha256`, `sha256`) | 内容寻址；同一定位/引文复用；不因会话改变 |
| `claim_id` / `citation_id` | 会话内序号/ID（如 `c_<session>_NN`、`cit_<session>_NN`） | 会话内稳定、不复用；citation 不迁移解析版本 |
| `session_id` | `s_` + UTC 时间戳 + 随机 hex | 唯一；`thread_id = session_id`；重问新会话 |
| `run_id` | 显式稳定运行 ID | 不自动重命名/合并；不同工况/器件/后做实验分开 |
| 观测主键 | `(run_id, physical_row)`；严格递增时 `(run_id, t)` 唯一 | 原值不可覆盖；冲突显式处理 |
| `artifact_id` / `revision`（View Artifact） | `art_` + hash(`type`, `tool`, 基础 `run_ids`/`evidence_ids` 集合, 查询键)；`revision` 从 1 单调递增 | 同一输出意图下 `artifact_id` 稳定；数据/参数/spec 变化产生新 `revision`，旧 revision 保留；另存新视图生成新 `artifact_id`（[08](08-data-and-contracts.md)、[09](09-view-artifacts.md)） |
| `review_id` | `rv_` + 唯一序号/随机 | 只追加；新复核不覆盖旧记录 |
| `call_id` | `tc_` + 唯一序号/随机 | 每次调用唯一；失败也记录 |
| `receipt_id` | `r_` + hash(`kind`, `subject`, `payload_sha256`) | 内容寻址、追加式；同内容同 ID；不同调用可共用同一回执并由 `tool_calls` 区分 |
| `payload_sha256` | 回执 `payload_json` 规范化 JSON 的 SHA-256 | 覆盖整个 payload（含 `schema_version`/`status`/`warnings`/`langsmith_run_id`/`args_sha`/`idempotency_key`）；不含 `created_at` |
| `data_hash` | 工具输出 `data` 规范化 JSON 的 SHA-256 | 只覆盖数据，不含展示 spec/主题/locale；用于工件与导出复核；展示性 spec 另以 `spec_hash` 固定 |
| `input_hash` | 可见观测行（run/物理行/原值/规范值/单位）+ `as_of`/`delay` + 参数 | 预测/比较的输入指纹；不读不可见行 |

**不变量**：

1. ID 不复用、不原地改写；解析/模型/配置变化产生新版本或新记录，历史引用保持可解析。
2. `citation.sha256` 等于所在 `artifact.sha256`；`evidence_span.sha256` 等于 `citation.sha256`；`quote` 可回查原文。
3. 回执、`human_reviews`、`tool_calls` 只追加；更正用新记录 + 原因，不 UPDATE/DELETE 旧行（工具层约束并以 SQLite 触发器/权限加固）。
4. `receipt_id` 与 `payload_sha256` 可互相校验；`tool_calls.receipt_id` 必须存在。
5. 版本字段（`schema_version`、`tool_version`、`parser/parser_version`、`model/model_version`/`checkpoint_hash`、`prompt_version`/`rule_version`、`flint_version`、`renderer_version`）固定入回执；执行时禁用“latest”，不静默漂移。
6. `langsmith_run_id` 存回执 payload，供本地回执与 LangSmith trace 关联；LangSmith 丢失不影响本地回执、证据链与 verify 的核验。

## 4. 回执（receipts）

### 4.1 表与字段

目标表（以 [08](08-data-and-contracts.md) 为准）：

`receipts(receipt_id PK, kind, subject, payload_json, payload_sha256, created_at)`

| 字段 | 说明 |
| --- | --- |
| `receipt_id` | 内容寻址 ID；`r_` + hash(`kind`, `subject`, `payload_sha256`) |
| `kind` | 回执类型（见 4.2）；普通工具调用 `tool`，领域动作 `parse`/`verify`/`forecast`/`compare`/`score`/`artifact`/`export`/`review` 等 |
| `subject` | 稳定对象引用：`source_id`/`parse_id`/`session_id`/`claim_id`/`run_id`/`artifact_id`/`call_id`/导出文件等 |
| `payload_json` / `payload_sha256` | 规范化 JSON 与哈希；固定含 `schema_version`、`status`（`ok`/`failed`；业务状态如 `insufficient_evidence` 在 payload 内）、`warnings`、`langsmith_run_id`；按动作含 `args_sha`、`idempotency_key`、工具/模型/解析版本、参数、输入/结果哈希、错误码与耗时 |
| `created_at` | 写入时间；不参与 payload 哈希 |

- `langsmith_run_id` 在 payload 内（trace 于 `persist` 前启动，ID 已知）；LangSmith 丢失不影响本地回执、证据链与 verify 的核验；不把整篇 PDF/sealed 内容写入回执。

- 追加式：不覆盖历史；修正以新回执（`verify`/`review`）表达；同内容多次调用复用 `receipt_id`，每次调用仍由 `tool_calls` 留一行。
- 写回执与业务写入在同一事务或可恢复作业中完成；失败调用也写 `status=failed` 的回执。
- 回执不可作为唯一证据：结论仍需 `evidence_span`/观测行/工件数据链；回执证明“执行与参数/版本/哈希”，不证明内容正确。

### 4.2 回执类型

| kind | subject | payload 关键内容 | 写入者 | v0.1 现状 |
| --- | --- | --- | --- | --- |
| `source_import` | source/artifact | `sha256`、`storage_kind/uri`、Zotero item/attachment、`expected_sha`、`sha_verified`、metadata 摘要 | 导入 | 已实现 |
| `parse` | `parse_id` | sha、parser/版本、`config_hash`、status、页数、低文本页、OCR、覆盖率、回退/warnings | 解析作业 | 目标（当前解析信息在 `parse_versions`，未写回执） |
| `tool` | `call_id` | 工具/版本、参数哈希、输入哈希、结果哈希、状态、错误码、耗时、版本 | Dispatcher | 目标 |
| `ask` | `session_id` | 问题、scope、mode、requested/effective mode、模型/提示版本、status、检索统计、evidence_ids、claims 数、artifacts、note | Runtime `persist` | 已实现（字段以 v0.1 实现为准） |
| `verify` | 被核验对象 | target_type/ref、各维度检查、issues、warnings、报告哈希 | `provenance.verify` | 目标（v0.1 有 verify 报告，未写回执） |
| `forecast` | prediction/artifact | `run_id`、`as_of`、`delay`、`horizon`、模型/版本/参数、`input_hash`、`result_hash`、状态、warnings | `forecast.trend` | 目标 |
| `compare` | comparison/artifact | `run_ids`、窗口、`as_of`/`delay`、条件字段、覆盖、`result_hash` | `compare.conditions` | 目标 |
| `score` | score/artifact | `prediction_ref`、`truth_window`、指标、分母/排除数、配置哈希、配对摘要 | `forecast.score` | 目标 |
| `artifact` | `artifact_id`/revision | type、schema_version、revision、`data_hash`、tool/参数、run_ids/evidence_ids、`spec_source`、`flint_version`、`langsmith_run_id` | `artifact.create`/Builder | 目标 |
| `export` | 导出文件/artifact | `artifact_id`、format、文件 SHA、`renderer_version`、`flint_version`、provenance 引用 | `artifact.export` | 目标 |
| `review` | `review_id`/target | `reviewer`、verdict、reason、`form_json`、`human_reviews` 引用 | `review.create` | 目标 |
| `eval` | eval run | 数据集/真值哈希、候选配置、指标、分母、失败清单 | 本地评测 runner（评测区保存，不进运行时库） | 目标 |

> `run.ingest` 等普通工具调用写 `kind=tool`（`payload.tool` 记工具名）；`migration`/`index` 为维护类回执，由迁移/索引重建脚本写入，不进入问答链。

示例（`forecast` 回执）：

```json
{
  "receipt_id": "r_...",
  "kind": "forecast",
  "subject": "art_...",
  "payload_json": {
    "schema_version": 2,
    "status": "ok",
    "tool": "forecast.trend",
    "tool_version": "1.0.0",
    "run_id": "weseler-piperion-fe-co",
    "as_of": "2026-12-31T00:00:00Z",
    "delay_s": 600,
    "horizon": {"steps": 12, "target_t": [7200, 7800]},
    "model": "chronos",
    "model_version": "...",
    "params": {"context_length": 64},
    "input_hash": "...",
    "result_hash": "...",
    "data_hash": "...",
    "warnings": [],
    "args_sha": "...",
    "idempotency_key": "...",
    "langsmith_run_id": "ls_..."
  },
  "payload_sha256": "...",
  "created_at": "2026-12-31T00:00:00Z"
}
```

## 5. 核验（verify）

### 5.1 流程

1. **定位对象**：`target_type`（claim/citation/evidence/artifact/run/export/…）与 `target_ref`；读取 ID、版本与对应回执/`tool_calls`。
2. **完整性**：ID 与版本引用存在；`payload_sha256` 重算一致；`tool_calls.receipt_id` 存在；工件的 `output_artifacts` 与 `provenance` 字段齐全；`evidence_span` 与 citation/claim 的绑定完整。失败即记 `integrity`。
3. **源匹配**：仅读原件重算 SHA-256，必须等于 `artifact.sha256` 与 `citation.sha256`；核对 `storage_kind/uri` 与来源映射；Zotero 只读；DOI 区分 `doi_asserted` 与 `doi_verified`（未独立核验的不得写成已验证）；数值任务核对原表 SHA、`run_id`/`physical_row`、单位换算与 `science_source` 定位。
4. **定位/复算**：
   - 文献：`quote` 是 `chunk`/`parse_unit`/`pages` 的精确子串；`char_start/char_end`、`page`、`bbox` 与解析版本一致；用记录的 parser/版本/配置重读/重抽该页（Poppler 基线；MinerU 可得时按其版本）；低文本/OCR 记 warning；版本不一致记 warning，不静默改用新解析。
   - 数值/工件：按 `as_of`/`delay` 重算可见行与 `input_hash`；确定性基线可按记录参数重算并核对 `result_hash`/`data_hash`；零样本模型核对版本/配置/输入，能复现则记复现，不能逐位复现则记“版本一致/不可逐位复现”并说明设备差异，不冒充精确复现；评分配对、目标窗、分母/排除数重算；导出文件字节 SHA 与 manifest 一致。
5. **解释**：检查 claim 与 citation/evidence_id 的绑定、是否仅引用给定证据、是否存在越界/丢弃记录；机器答案默认 `interpretation_verified=false`；自动支持度检查只作辅助信号，不替代语义判断；语义支持由人工复核确认/争议。
6. **人工复核**：读取该对象最新及历史 `human_reviews`；`verdict` 取 `human_verified`/`disputed`/`rejected`；保留历史与理由；不自动通过。
7. **报告**：按维度输出 `pass / warn / fail / not_checked`，列出 issues/warnings 与覆盖范围；不输出无范围的单一 `verified`。
8. **留痕**：写 `verify` 回执并追加报告；不改写、不删除被核验记录；再次核验追加新回执。核验不依赖 LangSmith。

### 5.2 核验等级（不混为“已验证”）

| 维度 | 核查内容 | 通过意味着 | 不代表 | 失败/告警/状态 |
| --- | --- | --- | --- | --- |
| 完整性 | ID/版本/回执/链完整，哈希匹配，`tool_call→receipt` 可追 | 记录未被篡改、链路可追 | 内容真实/结论正确 | `receipt_hash_mismatch`、`trace_incomplete` 等 |
| 源匹配 | 重算原件 SHA 与 `artifact.sha256` 一致；来源/角色/许可可定位；DOI 状态如实标注 | 字节与来源一致 | 作者结论正确；DOI 必已核验 | `sha256_mismatch`、`source_file_missing`、`doi_unverified`(提示) |
| 定位 | quote 精确子串；page/char/bbox/parse 版本一致；重读/重抽页一致；低文本/OCR 可见 | 文本确在原件该位置 | 语义/解释正确；跨实验适用 | `quote_not_found`、`quote_sha_mismatch`、`page_out_of_range`；`page_is_low_text`(warning)、`ocr_limited`(warning) |
| 解释 | claim 绑定有效 evidence、仅用给定证据、未越界引用；机器与人工状态分开 | 引用绑定合规、解释经人工确认（如已复核） | 自动等于真实；LLM 自评通过 | `interpretation_verified=false`（默认状态）、`citation_out_of_scope`（在写入前丢弃） |
| 人工复核 | 复核人、时间、结论、理由、表单、历史；争议保留 | 有人对解释负责的记录 | 客观真理；可替代实验复现 | `disputed`、`review_missing`(提示) |

数值与工件扩展维度（与 [05](05-numeric-analysis.md) 对应）：

| 维度 | 核查内容 | 通过/告警 |
| --- | --- | --- |
| 源表与行 | 原表 SHA、`run_id`/`physical_row`、原值/规范值/单位换算、缺失/事件/删失 | `sha256_mismatch`、`run_row_mismatch`、`unit_mismatch` |
| 可见性 | `as_of`/`delay`、可见行、协变量截止可知、`input_hash`；预测未读目标窗 | `input_hash_mismatch`、`leakage_suspected`（fail） |
| 复现性 | 确定性基线可按参数逐位复算；零样本模型版本/输入一致；不能逐位复现时显式说明 | `reproduced` / `reproduced_with_tolerance` / `not_reproducible`(warning/fail 按配置) |
| 评分 | `prediction_ref`、目标窗、配对、分母/排除数、配置哈希、分 horizon/run | `score_mismatch`、`score_truth_missing`（排除并报分母） |
| 导出 | 导出文件字节 SHA、manifest、`data_hash`、`flint_version`/渲染器版本 | `export_hash_mismatch`、`data_hash_mismatch` |

> 报告可给出“已核范围”列表（如 `verified_scope: ["integrity","source_match","location"]`），但不得把未覆盖维度写成已验证；`interpretation_verified` 默认 false，只有人工复核确认后才可置真，并保留复核记录。

## 6. 人工复核（human_reviews）

目标表：`human_reviews(review_id PK, target_type, target_ref, reviewer, verdict, reason, payload_json, created_at)`（字段以 [08](08-data-and-contracts.md) 为准；`form_json`、修订前后值与 `schema_version` 存 `payload_json`）。

- `target_type/ref`：claim、citation、evidence_span、artifact、run、observation、score、export、digitized_*、form；同一对象可多次复核。
- `verdict`：`human_verified`（确认）/ `disputed`（争议）/ `rejected`（不通过、需修正）；`reason` 必填；`reviewer` 为人类标识（姓名/账号）；`created_at` 记录时间；`payload_json.form` 保存 JSON Schema 表单答案（[09](09-view-artifacts.md)）。
- 写入路径：UI 表单或 CLI → `/api/review` → `review.create`（`actor=human`）→ `human_reviews` + `review` 回执；模型与 Runtime 不得写入或自动通过。
- 状态：机器/抽取默认 `extracted`/`machine`；人工确认后显示 `human_verified`，争议显示 `disputed`；派生状态可由最新复核计算，但历史全部保留；新复核追加，不 UPDATE/DELETE。
- 争议：保留双方记录与理由；UI 同时显示最新结论与历史；不自动仲裁；评测报告可标注争议样本。
- 人工复核不修改原始数据/原件/citation 文本；如需纠错，应新增记录/新解析版本/新工件并说明理由；复核记录不能替代实验复现或改写真值。
- 人工复核是解释层级的证据，不等于“客观真理”；`interpretation_verified` 只表示“有人核过该解释”，不表示作者结论正确。

## 7. 失败语义

| 情形 | 处理 | 不得做 |
| --- | --- | --- |
| verify 失败（哈希/引文/定位/复现） | 标记对应维度 fail，保留记录与原件，报告 issues；允许人工复核/重新核验；追加新回执 | 不自动删除 claim/citation/artifact；不改写原件；不静默修复 |
| 低文本页 / OCR | 记 warning 与覆盖率/OCR 标记；引用仍可定位但置信受限；UI 与回执可见 | 不当作失败删除；不把 OCR 文本当完全可靠；不隐藏限制 |
| 越界/无效引用 | 在 `validate_citations` 中丢弃，不写成有效 claim；记录丢弃数与原因；无有效 claim 时回退/abstain | 不静默换成其他证据；不把无效引用计入引用支持 |
| 无有效证据 | `status=insufficient_evidence`/abstain；note 说明已检索范围与覆盖限制；写 `ask` 回执 | 不编造 claim/citation；不说“文献中不存在” |
| 模型失败/未配置 Key | 回退 evidence 摘录 + note；回执记录 requested/effective mode 与原因 | 不假装 LLM 模式成功；不把回退结果标为模型归纳 |
| trace 缺失 | 本地链缺失 → `trace_incomplete`（核验失败/不完整）；LangSmith trace 缺失只是旁路告警，不影响本地回执有效性 | 不用 LangSmith trace 补造本地链；不把“有 trace”当核验通过 |
| 哈希不符 | `sha256_mismatch`/`receipt_hash_mismatch`/`data_hash_mismatch`/`export_hash_mismatch`；保留现场，人工复核，必要时从只读原件重新导入为新版本 | 不自动换源、不覆盖旧记录、不删原件 |
| 版本漂移 | 记录 warning；使用历史回执中的版本；可另行新解析/新模型版本作为新记录 | 不静默用新版本重写旧引用/旧回执 |
| 评分目标缺失/不可观测 | 从相应指标分母排除并报数量；不补值；`forecast.score` 返回分母/排除数 | 不把缺失当真值、不把计划结束当失效 |
| 工具失败/超时 | `tool_calls.status` 写 `error`/`timeout`/`budget_exceeded`，对应回执 `status=failed` 并记错误码；不返回半成品；可幂等重试 | 不吞异常为空结果；不把降级当完整成功 |

通用原则：**未命中不等于不存在**；**降级/回退必须显式**；**失败保留现场**；**不静默换源/换版本/换证据**。

## 8. LangSmith 关联与数据边界

- LangSmith 用于 LangGraph 节点/工具/模型 IO/evidence_ids/延迟的 trace 与开发集 experiments；本地 `receipts`（`ask`/`tool`/`forecast` 等）写 `langsmith_run_id` 关联；回执/证据链/verify 是权威。
- LangSmith 不可用或被关闭时：本地问答、预测、回执与 verify 照常工作，`langsmith_run_id` 为空；不把 trace 缺失作为本地核验失败；不因 trace 改写回执。
- **数据边界**：只记录必要的问题、有限证据窗口、工具参数/结果元数据、模型输入输出摘要；不上传整篇 PDF/SI/原始表全文、不上传 `evals/sealed` 真值或人工标注、不上传密钥；模型输入按证据窗口预算控制。
- **开发 vs 最终**：LangSmith 仅用于开发集/调试/实验；最终测试在本地 `evals/sealed` + 本地 runner 执行，测试集只评不调参，结果不写回测试真值；需要改评测集则新版本（[07](07-evaluation.md)）。
- 观测平台只保留一套：LangSmith 为主（毕设可用云端）；若数据不能出域改用自托管方案时不同时运行两套；更换平台不改变本地回执权威。
- `langsmith_run_id` 是关联字段，不参与 `payload_sha256`；trace 删除/重跑不改变本地记录；新的调用产生新的回执/调用记录。

## 9. 导出与篡改检测

### 9.1 导出

- 导出对象：View Artifact 数据（CSV/JSON）、渲染图（PNG/SVG）、表格、证据卡/报告；每个导出带 `provenance`/manifest：`artifact_id`、`data_hash`、工具/参数/`run_ids`、模型/版本、`as_of`/`delay`、`flint_version`/`renderer_version`、`receipt_id`、导出时间与导出文件 SHA-256。
- 写 `export` 回执；导出不改变原工件；同一数据/参数/渲染器版本重复导出应得到相同数据哈希；渲染图字节哈希按实际文件记录（渲染环境/版本入 provenance，不把 PNG 字节哈希等同于数据哈希）。
- CSV/JSON 导出保留单位、缺失、物理行（数值）与来源定位；不把缺失填 0；不把数字化点当原始观测。
- 导出内容默认不含 `evals/sealed` 真值；评测导出在评测区单独管理。

### 9.2 篡改检测

| 对象 | 检测方式 | 失败码/结果 |
| --- | --- | --- |
| 原件 PDF/SI/源表 | 重算字节 SHA 与 `artifact.sha256`/`citation.sha256` 比较 | `sha256_mismatch` |
| 引文/证据 | `quote` 精确子串、`quote_sha256`、`page`/`char`/`bbox`、重读/重抽页 | `quote_not_found`、`quote_sha_mismatch`、`page_out_of_range` |
| 回执 | 重算 `payload_sha256` 与 `payload_json`（键排序、UTF-8） | `receipt_hash_mismatch` |
| 工具调用 | 重算 `tool_calls.args_json` 哈希，与回执 payload 的 `args_sha`、`result_ref` 对照 | `tool_call_mismatch` |
| 工件 | 重算 `data` 的 `data_hash` 与 `provenance`、工具结果对照 | `data_hash_mismatch` |
| 数值运行 | 原表 SHA、`physical_row`、原值/规范值、`input_hash`、基线复算 | `input_hash_mismatch`、`run_row_mismatch` |
| 评分 | 目标窗、配对、分母、配置哈希 | `score_mismatch` |
| 导出 | 导出文件字节 SHA 与 manifest/`export` 回执 | `export_hash_mismatch` |

- 检测到篡改：报告 fail、保留现场、不自动删除/不自动“修复”；人工复核；必要时从只读原件重新导入为新版本（新 SHA 或新记录），旧记录保留并标记问题。
- `serve`/API 读取原件只按 DB 登记，不接受任意路径；存储句柄不暴露给节点；回执/claims 的写接口不提供直接 UPDATE/DELETE。
- 不使用区块链/外部公证：本地追加式回执 + 内容哈希 + 原件只读 + 备份已满足毕设审计；备份与 Git 策略见 [08](08-data-and-contracts.md)。

## 10. 当前状态（v0.1）

| 能力 | 当前 v0.1 |
| --- | --- |
| 文献链 | `sessions/claims/citations/retrieval_log/receipts` 已实现；citation 经 `chunk_uid` 回查 `parse_versions`、`artifacts.sha256`、`sources`；尚无独立 `evidence_span`/`parse_units`/bbox |
| trace | `provenance.trace_session`（CLI/HTTP）可用 |
| verify | `provenance.verify_session`：重算 SHA、重读 `pages`、重抽页核对 quote；已可用；未按五维分级输出完整报告，未写 `verify` 回执 |
| 回执 | 仅 `source_import` 与 `ask`；无 `parse`/`verify`/`tool`/`forecast`/`compare`/`score`/`artifact`/`export`/`review`/`eval` 回执，无 `langsmith_run_id` |
| 工具调用/复核 | 无 `tool_calls`、无 `human_reviews`、无人工复核表单/API |
| 数值/工件链 | 无 `science_*`、`output_artifacts`、导出 manifest/回执 |
| 测试 | 7 个单元测试通过（导入/解析/检索/范围/引用/篡改检测/LLM 伪造引用回退）；无证据链全链、回执追加、人工复核与导出篡改测试 |

当前差距、验收与风险以 [../../status.md](../../status.md) 为准；本仓库不把目标链描述为已实现。

## 11. 验收条件

1. 每条有效 claim 的 trace 能返回 `claim → citation → evidence_span → chunk → parse_unit → parse_version → artifact SHA → source` 完整链；`trace` 不完整时返回 `trace_incomplete`，不伪造；文献与数值/工件链均可追到原件。
2. `evidence_span` 的 quote 与原件/解析精确子串一致；跨页/跨 unit 拆条；重解析后旧 citation 仍指向旧 `parse_id`。
3. `verify` 按完整性/源匹配/定位/解释/人工复核分维度输出；报告不出现无范围的单一“已验证”；`interpretation_verified` 默认 false；人工确认/争议有记录。
4. 篡改任一环节（原件字节、quote、回执 payload、工件 data、导出文件、观测行/输入哈希）都能被对应哈希/重算检查发现；失败不自动删除/修复。
5. 回执覆盖 `source_import/parse/ask/tool/verify/forecast/compare/score/artifact/export/review` 等；追加式、可分页查询、`payload_sha256` 可重算；`tool_calls` 与回执可互相定位；`langsmith_run_id` 在 payload 内可关联，LangSmith 丢失不影响本地核验。
6. 人工复核通过表单/API 写入 `human_reviews`，只追加，保留 reviewer/time/理由/争议历史；模型与 Runtime 不能自动通过；争议样本在 UI 与评测中可见。
7. 低文本/OCR、越界引用、abstain、模型回退、trace 缺失、版本漂移、评分缺失分别按 7 节语义处理；不静默换源/换版本；未命中不推断为不存在。
8. LangSmith 关闭/不可用时本地问答、回执与 verify 不受影响；不上传整篇 PDF、原始表全文与 sealed 真值；开发实验与最终 sealed 测试分离。
9. 数值链：`output_artifact → provenance → run/observation/source` 与 `tool_call → receipt` 完整；as-of/delay 可见性、输入哈希、模型版本、评分分母与导出哈希可复核。
10. 保留现有 7 个单测；新增证据链/回执/人工复核/导出/隔离测试；测试集只评不调参。

## 12. 与其他文档的关系

- 原件/解析/证据字段：[02 文献解析与证据](02-literature-evidence.md)；检索问答与引用校验：[10 RAG](10-rag-pipeline.md)。
- 工具契约/回执写入点：[04 共用工具](04-shared-tools.md)；数值/时序与显式评分：[05 数值分析](05-numeric-analysis.md)。
- 数据表/权限/备份：[08 数据与契约](08-data-and-contracts.md)；View Artifact/导出/表单：[09 View Artifact](09-view-artifacts.md)。
- 观测与评测边界：[07 独立评测](07-evaluation.md)；会话/检查点与 LangSmith trace：[03 Runtime 与会话](03-runtime-session.md)；当前状态：[../../status.md](../../status.md)。