# 功能架构 08：数据与契约

日期：2026-12-31  
定位：**最终目标方案**。目标为 SQLite 项目库 v2（22 张表，含 FTS5 虚表）+ FAISS 向量 + 文件系统原件 + 独立 LangGraph checkpoint + 独立 sealed 真值；当前 v0.1 只有 11 个常规表 + FTS5（`schema_version=1`），差距见 [../../status.md](../../status.md)。  
关联：[整体架构](../overall.md)、[02 文献解析、存储与证据](02-literature-evidence.md)、[05 数值分析](05-numeric-analysis.md)、[06 寻踪、回执与核验](06-provenance-receipts.md)、[07 独立评测](07-evaluation.md)、[09 View Artifact](09-view-artifacts.md)、[10 RAG 最终方案](10-rag-pipeline.md)、[最终模块实现表](../../implementation/final-module-implementation.md)。

## 1. 总体存储与边界

存储采用 **SQLite 项目库 + FTS5/FAISS + 文件系统原件 + 独立 checkpoint + 独立 sealed** 的混合结构，不把全部内容塞进数据库，也不把关系散成多套文件：

- **SQLite 项目库** `data/notebook.sqlite`：元数据、原件登记、版本化解析、证据、会话、引用、回执、工具调用、人工复核、运行观测与输出工件；WAL 模式，`PRAGMA foreign_keys=ON`。
- **FTS5**：`chunks_fts` 外部内容表，BM25 稀疏检索；可重建。
- **FAISS**：`data/faiss/`，bge-m3（1024 维）稠密向量；与 `chunk_embeddings` 映射对应；可重建。
- **文件系统原件**：Zotero 原件路径只读引用；上传副本写 `data/sources/<sha>.pdf`；数据库只存 SHA-256、路径/URI、角色与版本，不存 PDF/SI/源表的 BLOB。
- **独立 checkpoint**：`data/langgraph-checkpoints.sqlite`（`langgraph-checkpoint-sqlite`，`thread_id = session_id`），只承载执行状态，不是业务事实源。
- **独立 sealed**：`evals/sealed/` 放评测真值/标注/冻结哈希；不在项目库，运行时/检索/模型不可读。

### 1.1 事实源、派生与非事实源

| 层次 | 内容 | 位置 | 规则 |
| --- | --- | --- | --- |
| 原始事实 | PDF/SI/源表/图表原图字节 | Zotero 路径（只读）或 `data/sources/<sha>.pdf` | 不改原件；SHA-256 是身份；不存 BLOB |
| 结构化事实 | `sources`、`artifacts`、`artifact_source`、`parse_units`、`parse_versions`、`evidence_span`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`、`tool_calls`、`human_reviews`、`science_run`、`science_source`、`science_observation`、`output_artifacts` | `data/notebook.sqlite` | 版本化/追加；关系约束；备份对象 |
| 派生可重建 | `pages`、`chunks`、`chunks_fts`、FAISS 向量与 `chunk_embeddings` 映射 | 项目库 + `data/faiss/` | 从原件与 parse 版本按固定规则重建；不承担原始事实 |
| 执行状态 | LangGraph checkpoint | `data/langgraph-checkpoints.sqlite` | 只用于会话恢复；丢失/replay 不改变 `sessions/claims/citations/receipts` 事实 |
| 评测真值 | 问题、答案要点、必引证据、真值窗口、标注、裁决 | `evals/sealed/` 与 `evals/dev/` | 不进项目库；sealed 运行时不可读；只评不调参 |
| 非事实源 | LangSmith trace/experiments、Open Notebook 自带 RAG/向量库/数据库、Flint 渲染结果 | 外部/前端 | 只做观测、UI 或渲染；失败不影响本地事实与回执 |

**为什么混合**：全文件方案会让文献、SI、证据、会话、回执之间缺少事务/外键/去重，容易回到多份台账对不上的状态；全 BLOB 方案会让库随 594.6 MB 原件及 SI/源表膨胀，备份、恢复、vacuum、并发与浏览器 Range 读取都变差。数据库存关系与证据，文件系统存字节，各自承担擅长的事。

### 1.2 数据架构图

![数据与存储](../diagrams/data.png)

```mermaid
flowchart LR
  subgraph L1["原始事实（只读）"]
    Z["Zotero 原件路径<br/>storage_kind=zotero_path"]
    U["data/sources/<sha>.pdf<br/>上传副本"]
  end
  subgraph L2["SQLite 项目库 data/notebook.sqlite（v2：22 表）"]
    CORE["sources · artifacts · artifact_source<br/>parse_versions · parse_units · evidence_span<br/>sessions · claims · citations · retrieval_log<br/>receipts · tool_calls · human_reviews<br/>science_run · science_source · science_observation<br/>output_artifacts"]
    DER["派生：pages · chunks<br/>chunks_fts · chunk_embeddings"]
  end
  subgraph L3["独立存储与索引"]
    FAISS["data/faiss/<br/>index.faiss · id_map.json · meta.json"]
    CK["data/langgraph-checkpoints.sqlite<br/>thread_id = session_id（非业务真值）"]
    SEAL["evals/dev 与 evals/sealed<br/>sealed 运行时不可读"]
  end
  LS["LangSmith<br/>trace / dev experiments（非事实源）"]
  RUN["本地评测 runner"]
  REP["evals/runs/<run_id>/<br/>report · failures · receipt"]
  Z --> CORE
  U --> CORE
  CORE --> DER
  DER --> FAISS
  CORE -. "trace / dev 实验" .-> LS
  CORE -. "按 session 恢复" .-> CK
  SEAL --> RUN
  RUN --> REP
```

图中 sealed 只与本地评测 runner 相连；Runtime 侧没有任何指向 sealed 的边。checkpoint 与 LangSmith 也不进入 `sessions/claims/citations/receipts` 的事实定义。

## 2. 目标 v2 表清单与关键字段

目标 schema 共 **22 张表**（含 `chunks_fts` 虚表），`meta.schema_version = "2"`。所有时间使用 UTC ISO-8601；JSON 字段存规范化 UTF-8；布尔存 0/1；所有枚举在应用层校验并以 `CHECK` 约束兜底；所有写操作在事务内完成。

### 2.1 元数据、来源与原件

| 表 | 作用 | 关键字段 | 约束/不变式 |
| --- | --- | --- | --- |
| `meta` | 库级元数据与版本 | `key PK · value · updated_at`；键含 `schema_version`、`created_at`、`app_version`、`embedding_model`、`index_version`、`corpus_as_of` | `schema_version` 只由迁移推进；不存密钥、不存 sealed 信息 |
| `sources` | 文献/来源登记 | `source_id PK · record_id · zotero_item_key · title · authors · year · venue · doi · abstract · url · item_type · decision · reason · reading_scope · tags · metadata_source · created_at · updated_at` | `decision ∈ {core, topic, method, background, exclude, pending}`；缺失留空，不猜 DOI/作者；`record_id` 对应台账；`metadata_source` 记录 Zotero/上传/台账 |
| `artifacts` | 原件登记（正文/SI/源表/图） | `sha256 PK · source_id FK · filename · role · kind · media_type · version · license · source_ref · size_bytes · storage_kind · storage_uri · current_parse_id · added_at` | `role ∈ {main, si, source_data, figure}`；`kind ∈ {pdf, table, image, dataset, other}`；`media_type` 为 MIME；`storage_kind ∈ {zotero_path, file_path, external_path}`（`file_path` 指 `data/sources/<sha>.pdf`）；`sha256` 为原文字节 SHA-256；不存 BLOB；`current_parse_id` 指向当前采用的解析版本 |
| `artifact_source` | 原件与来源/角色的多对多关联 | `sha256 FK · source_id FK · role · origin_kind · origin_ref · locator · is_primary · added_at`；PK(`sha256, source_id, role, origin_kind, origin_ref`) | 同一 SHA 可多来源/多角色；每个 artifact 至少有一条来源记录；`origin_kind ∈ {zotero_attachment, upload, external_path, url, old_repo}`；`origin_ref` 保留 Zotero 附件键/路径/URL；不覆盖旧来源 |

`artifacts.version` 表示作者/发布版本或导入批次（如 `published`、`SI-v1`、`author-v2`）；`license` 记录许可/未知；`source_ref` 记录外部引用的原始标识（Zotero 附件键、DOI、URL、旧仓库路径），不得用它替代 SHA 身份。

### 2.2 解析与检索派生

| 表 | 作用 | 关键字段 | 约束/不变式 |
| --- | --- | --- | --- |
| `parse_versions` | 版本化解析记录 | `parse_id PK · sha256 FK · parser · parser_version · model_version · config_hash · status · page_count · pages_with_text · low_text_pages · ocr_pages · coverage · warnings · created_at` | `parser ∈ {mineru, poppler}`（OCR 记在 `ocr_pages`/`parse_units.ocr`，不单列 parser；若实现独立 OCR 回退再扩展枚举）；`status ∈ {ok, partial, no_text, failed}`；`UNIQUE(sha256, parser, parser_version, config_hash)`；成功后只读；重解析/升级/改配置新增版本；`failed` 重试新增记录并写回执，不覆盖成功版本 |
| `parse_units` | 结构解析单元 | `unit_id PK · parse_id FK · sha256 · source_id · unit_type · page · bbox_json · section_path · order_index · char_start · char_end · text · parent_unit_id · table_id · row_idx · col_idx · ocr · confidence · created_at` | `unit_type ∈ {section, paragraph, table, table_cell, figure_caption, equation}`；`bbox` 位于页内；`table_cell` 通过 `parent_unit_id`/`table_id` 归属表格；`section_path` 记录章节路径；`order_index` 在 parse 内稳定；`char_start/char_end` 指向页文本（若该单元来自页文本）；表格不摊平；`ocr` 标记 OCR 来源；按 parse 版本只追加 |
| `pages` | 解析页文本 | `(parse_id, page) PK · text · char_count · low_text` | 派生可重建；`page` 从 1 开始；`char_start/char_end` 的基准；低文本页显式标记；不当作原件 |
| `chunks` | 检索/引用切块 | `chunk_uid PK · parse_id FK · sha256 · source_id · page · char_start · char_end · ordinal · text · chunk_kind · unit_type · section_path · bbox_json · token_count · overlap_prev · overlap_next · role · section_type · ocr · created_at` | 文本块约 250–450 词；表格/图注/公式独立；相邻块重叠约 40 词；`chunk_kind ∈ {text, table, figure_caption, equation}`；`role/section_type/ocr` 供 metadata filter；切片须与页/单元文本一致；不拼跨页假引用；同 parse 版本重建后 `chunk_uid` 稳定 |
| `chunks_fts` | FTS5 全文索引 | 虚表：`text`；外部内容表 `content=chunks`；`tokenize=porter unicode61 remove_diacritics 2`；触发器同步 | 派生可重建；BM25 稀疏召回；不存权威文本；与 `chunks` 行数一致；重建命令见第 5 节 |
| `chunk_embeddings` | 向量映射与版本 | `chunk_uid FK · model · model_version · dim · vector_id · index_version · norm · created_at`；PK(`chunk_uid, model, model_version, index_version`) | 当前默认 `model=bge-m3`、`dim=1024`；`vector_id` 对应 FAISS 行号且在同一索引内唯一；模型/版本/维度/索引版本显式；可重建；不存原始事实；旧索引保留到新索引切换成功 |

`pages`、`chunks` 的“派生”指可由原件 + 固定 parser/config 重新生成；`parse_units` 是 MinerU/OCR 的版本化处理结果，保留为可回查事实，重解析不删除旧版本。`chunk_uid` 和 `unit_id` 必须由确定性规则生成，保证从同一 `parse_id` 重建后与旧 `evidence_span` 仍能对上。

### 2.3 证据、会话与审计

| 表 | 作用 | 关键字段 | 约束/不变式 |
| --- | --- | --- | --- |
| `evidence_span` | 精确证据锚点 | `evidence_id PK · parse_id FK · chunk_uid FK · unit_id · locator · page · char_start · char_end · bbox_json · quote · quote_sha256 · sha256 · source_id · section_path · created_at` | `locator ∈ {chunk, unit, table_cell, figure_caption, page}`；`quote` 必须是所在页/单元/块文本的精确子串；`quote_sha256 = sha256(quote)`；`bbox` 位于页内；绑定历史 `parse_id`；追加式，不修改/删除；跨 unit 拆多条，不拼接 |
| `sessions` | 一次问答会话 | `session_id PK · question · scope · mode · model · prompt_version · filters_json · budget_json · status · answer · note · trace_id · langsmith_run_id · created_at · finished_at` | `status ∈ {answered, partial, evidence_only, insufficient_evidence}`；会话完成后答案不原地改写；修订作为新 session；`langsmith_run_id` 只是旁路关联，不是事实来源；不读 sealed |
| `claims` | 有效 claim | `claim_id PK · session_id FK · ordinal · text · verification · created_at` | `UNIQUE(session_id, ordinal)`；只有绑定有效 `evidence_id`/citation 的 claim 才落为有效 claim；`verification ∈ {extracted, machine, human_verified, disputed}`，初始为 `extracted`/`machine`，人工结论以 `human_reviews` 追加为准并派生同步；`unsupported[]` 记入回执/会话说明，不伪装成 claim |
| `citations` | claim 到证据的引用 | `citation_id PK · session_id FK · claim_id FK · evidence_id FK · ordinal · quote · page · sha256 · source_id · score · created_at` | `UNIQUE(session_id, ordinal)`；`evidence_id` 必填且指向 `evidence_span`；`quote/page/sha256` 与所引证据一致；引用固定解析版本；无效引用不写入 |
| `retrieval_log` | 检索/重排候选留痕 | `session_id FK · branch · query_id · chunk_uid · rank · score · matched_terms · filter_hash · created_at`；PK(`session_id, branch, query_id, chunk_uid`) | `branch ∈ {bm25, dense, rrf, rerank, mmr, final}`；候选属于该会话；记录过滤条件哈希与参数；按会话追加；用于评测/回放，不作为事实引用 |
| `receipts` | 追加式回执 | `receipt_id PK · kind · subject · payload_json · payload_sha256 · created_at` | `kind ∈ {source_import, parse, tool, ask, verify, forecast, compare, score, artifact, export, eval, review, migration, index}`；`payload_sha256 = sha256(规范化 payload_json)`；追加、不覆盖；同 `(kind, subject, payload)` 幂等；`run.ingest` 等普通工具调用用 `kind=tool`（`payload.tool` 记工具名），`provenance.verify` 写 `kind=verify`，`mineru.parse` 写 `kind=parse`；`migration`/`index` 为维护类回执；payload 含 `schema_version`、`status`、`warnings`、`langsmith_run_id`，以及适用的 `args_sha`、`idempotency_key`、工具/模型/解析版本、参数、输入/结果哈希；不写 sealed 内容 |
| `tool_calls` | 工具调用审计 | `call_id PK · session_id · step · tool · tool_version · args_json · status · error_code · result_ref · receipt_id FK · duration_ms · created_at` | 每次调用一条；`status ∈ {ok, error, timeout, budget_exceeded}`；工具须在 allowlist 内；必须有对应 `receipts`（`kind=tool`）；参数/结果引用可回放；`tool_calls` 不设 `args_sha`/`idempotency_key` 列，参数哈希与幂等键存回执 payload；不记录 sealed 读取 |
| `human_reviews` | 人工复核与确认 | `review_id PK · target_type · target_ref · reviewer · verdict · reason · payload_json · created_at` | `target_type ∈ {claim, citation, evidence_span, artifact, run, observation, score, export, digitized_table, digitized_curve, form}`；`verdict ∈ {human_verified, disputed, rejected}`；追加、不覆盖；冲突保留多条；当前状态按最新记录派生；`payload_json` 存表单答案（`form`）、修订前后值与 `schema_version`；不直接改原始数据 |

### 2.4 数值运行与观测

| 表 | 作用 | 关键字段 | 约束/不变式 |
| --- | --- | --- | --- |
| `science_run` | 运行/实验的稳定身份与变量映射 | `run_id PK · study · doi · source_id · sha256 · condition_key · control · device · product · time_column · value_column · time_unit · input_unit · canonical_unit · group_key · time_zero · created_at` | 不同工况/器件/后做实验分开；显式单位和列；同 SHA + 同运行身份幂等；不得自动合并/改名；`sha256` 指向来源原件/表；不读真值 |
| `science_source` | 运行来源（多对多） | `run_id FK · uri · locator · kind · sha256 · role · added_at`；PK(`run_id, uri, locator`) | `kind ∈ {author_txt, author_table, uploaded_table, zotero_attachment, digitized}`；`locator` 保留工作表/行区间/物理行；多来源不覆盖；`sha256` 可复核；数字化来源必须另有 `digitized_*` 工件与人工确认 |
| `science_observation` | 逐观测（物理行） | `run_id FK · physical_row · t_raw · t_s · raw_value · raw_text · value · unit · missing · available_at · delay_s · flags · created_at`；PK(`run_id, physical_row`)；`UNIQUE(run_id, t_s)` | 原值 `raw_value/raw_text` 不可改；`value` 为显式单位换算后的规范值，换算规则入回执；`missing` 显式且不补 0/不插值；`t_s` 严格递增；`available_at` 可记录来源可用时刻，`delay_s` 可记录固定出数延迟；`flags` 承载 `event`/`censored`/质量等标记（事件、删失、采样/质量，不替代原值，具体口径见 [05](05-numeric-analysis.md)）；`as_of`/`delay` 是查询与预测参数，由 `run.query` 按 `t_s <= as_of - delay` 与 `available_at <= as_of` 判断可见性，写入 `output_artifacts.provenance.params` 与回执，不写入观测；真值窗口只允许 `forecast.score` 在显式事后读取 |

预测、比较、评分结果不单设 `forecast_result`/`comparison_result` 表：数据落 `output_artifacts`（`data` + `provenance` 含 as-of/delay/窗口/模型/输入哈希），过程与评分落 `receipts` 与 `tool_calls`；真值窗口只在显式评分入口读取，评分结果同样入 `output_artifacts`/`receipts`。这样 22 表与 [05](05-numeric-analysis.md)、[09](09-view-artifacts.md) 的“结果转 View Artifact”契约一致。

### 2.5 输出工件

| 表 | 作用 | 关键字段 | 约束/不变式 |
| --- | --- | --- | --- |
| `output_artifacts` | View Artifact 持久化 | `artifact_id · revision · type · schema_version · title · data_json · spec_json · provenance_json · data_hash · interactive_json · evidence_ids_json · warnings_json · session_id · created_at`；PK(`artifact_id, revision`) | `type ∈ {chart, table, form, timeline, evidence, digitized_table, digitized_curve}`；`schema_version` 为工件契约版本（与 `meta.schema_version` 分开）；`data_hash = sha256(canonical_json(data))` 且等于 `provenance.data_hash`；旧 revision 不可变；`data` 必须来自确定性工具；LLM 只可写 `spec`/标题/注释并记录版本；`evidence_ids` 必须可解析；不存 sealed；新数据/参数/版本产生新 revision |

`provenance_json` 至少含 `tool`、`tool_version`、`run_ids`、`params`、`data_hash`、`flint_version`（非图表为 `null`）、`receipt_id`、`langsmith_run_id`；文献类图表可含 `evidence_ids` 引用；数值类 `run_ids` 指 `science_run.run_id`。完整 JSON 契约见 [09](09-view-artifacts.md)。

## 3. ID、哈希与版本契约

| 标识 | 生成规则 | 稳定性/不变式 |
| --- | --- | --- |
| `sha256` / `artifact.sha256` | 原文字节 SHA-256（小写十六进制） | 字节变则变；同一字节同身份；读/verify 时复核 |
| `parse_id` | `p_` + hash(sha256, parser, parser_version, config_hash) | 同文件同配置幂等；重解析/升级新增 |
| `unit_id` | 由 `parse_id`、`unit_type`、`page`、`order_index`、`bbox`、`text` 哈希确定 | 同一 parse 重建稳定；不跨版本保证相同 |
| `chunk_uid` | 由 `parse_id`、`ordinal`、`page`、`char_start`、`char_end` 确定性生成；v0.1 文本块沿用 `sha[:12]:p{page}:{char_start}-{char_end}` 以兼容旧引用；表格/图注等以 parse 命名空间补齐 | 同一 parse/同一规则下稳定；重建不改变；跨解析版本不保证相同 |
| `evidence_id` | `ev_` + hash(parse_id, chunk_uid, locator, page, char_start, char_end, quote_sha256) | 同证据幂等；追加式；不变 |
| `session_id` | `s_` + UTC 时间戳 + 随机 hex | 唯一；不重用 |
| `claim_id` / `citation_id` | 会话内序号（如 `c_<session>_NN`、`cit_<session>_NN`） | 会话内稳定 |
| `receipt_id` | `r_` + hash(kind, subject, payload_sha256) | 同内容幂等；追加式 |
| `call_id` | `tc_` + 唯一 ID（可含 session/step/重试序号） | 每次调用唯一；重试单独记录 |
| `run_id` | 显式稳定运行 ID，由导入/登记指定 | 不自动重命名/合并；不同工况分开 |
| `artifact_id` / `revision` | `art_` + 由 type、tool、基础 run/evidence 集合与查询键计算的稳定 ID；`revision` 从 1 单调递增 | 同一输出意图下稳定；数据/参数/spec 变化产生新 revision；另存为新视图时新 ID |
| `data_hash` | `sha256` 作用于规范化 JSON（键排序、UTF-8、无多余空白、数值有限） | 可重算；与 `data_json` 不一致即校验失败 |
| `quote_sha256` / `payload_sha256` | 对 quote 文本 / 规范化 payload JSON 取 SHA-256 | 用于校验引用与回执内容 |
| `dataset_version` | 评测 manifest 中的版本号 | 冻结后不变；变更产生新版本；不进运行时库 |

版本字段必须随记录固定：`meta.schema_version`（库结构）、`parse_versions.parser_version/model_version/config_hash`、`chunk_embeddings.model_version/index_version`、`sessions.model/prompt_version`、`output_artifacts.schema_version` 与 `provenance.flint_version`、`receipts.payload` 中的工具/模型/解析/规则版本；评测数据集版本由 `evals/*/manifest.json` 固定。`meta.schema_version`（库）与 `output_artifacts.schema_version`（工件契约）是两套独立版本号，均不得省略。

## 4. 不变式与幂等

1. **外键与事务**：`PRAGMA foreign_keys=ON`；所有跨表写入在事务内完成；父子关系使用 FK 与 `ON DELETE` 约束；禁止无引用的孤儿记录；`sessions/claims/citations` 删除仅作为受控维护操作，不随普通业务发生。
2. **SHA 与不存 BLOB**：`artifacts.sha256` 是原件唯一身份；`storage_uri` 只存路径/URI；原件文件不进入 SQLite；读原件前/verify 时重算 SHA；不匹配报 `sha256_mismatch`，不静默替换。
3. **证据与回执追加**：`evidence_span`、`receipts`、`tool_calls`、`human_reviews` 只追加，不更新/不删除；`output_artifacts` 以新 revision 追加；`sessions/claims/citations` 在会话完成后不原地改写（人工复核以 `human_reviews` 追加，`claims.verification` 仅作可重建的当前状态缓存）。
4. **重解析新增版本**：任何 parser/模型/配置变化都新增 `parse_id`；旧 `parse_versions/parse_units/pages/chunks` 保留；旧 `evidence_span/citations` 永远指向历史 `parse_id`；`artifacts.current_parse_id` 只在新版本校验通过后切换；不删除、不重写旧解析。
5. **能力边界**：`citations.evidence_id` 必须存在；`evidence_span.quote` 必须是所引页/单元/块的精确子串；`quote_sha256` 匹配；`bbox` 在页内；`chunk` 的字符区间与页文本一致；跨页/跨 unit 不拼假引用；低文本/OCR 只给 warning，不伪造文本。
6. **有效 claim 与弃答**：LLM 只能引用给定 `evidence_id`；无效/越界引用丢弃；无有效引用的 claim 不落库；全部无效时回退 evidence 或 `insufficient_evidence`；`unsupported[]` 记入回执/会话说明；status 与 note 必须能解释回退/弃答。
7. **枚举与取值**：所有枚举（artifact role/kind/storage_kind、parse status、unit_type、chunk_kind、session status、claim verification、review target/verdict、retrieval branch、receipt kind、tool status、artifact type、science_source kind）由应用层校验 + `CHECK` 双重约束；非法值拒绝写入并记录错误，不静默归一。
8. **幂等**：同 SHA 导入/上传幂等；同 `(sha256, parser, parser_version, config_hash)` 的解析幂等；同 `(chunk_uid, model, model_version, index_version)` 的 embedding 幂等；同 `(kind, subject, payload_sha256)` 的回执幂等；同工具 + 同参数 + 同 `data_hash` 的输出工件返回已有 revision；同运行身份 + 同 SHA 的 run 导入幂等；重复执行迁移/索引重建不产生重复记录。
9. **数值**：`raw_value/raw_text` 不可改；`value` 的换算规则显式可回放；`missing` 不补造；`t_s` 严格递增；预测/比较只读 `t_s <= as_of - delay` 的可见行；真值窗口只由显式 `forecast.score` 读取；预测/比较/评分结果进 `output_artifacts` + `receipts`；不把作者报告值、数字化点、原始观测混为同一真值。
10. **输出工件**：`data` 必须来自确定性工具结果（builder 只接受工具结果/`data_ref`，不接受 LLM 自由文本数值）；`data_hash` 可由 `data_json` 重算；`evidence_ids`/`run_ids` 可解析；`provenance.tool/tool_version/params/receipt_id` 必填；`flint_version` 对图表必填；旧 revision 不可变；不包含 sealed 内容。
11. **隔离**：`evals/sealed` 不写入 `data/notebook.sqlite`；项目库无 sealed 表或字段；Runtime 工具不读取 sealed；LangSmith/checkpoint 不写入业务事实表；Open Notebook 自带库不参与事实。

## 5. FTS5 / FAISS 可重建与重建命令

### 5.1 重建原则

- **FTS5**：由 `chunks` 外部内容表派生；`chunks` 变化后触发器同步；需要时可用 FTS5 的 `rebuild` 命令从 `chunks` 全量重建。
- **FAISS + `chunk_embeddings`**：由当前 `current_parse_id` 的 chunks 重新计算 bge-m3（1024 维）向量；写入新版本索引目录/文件，完成后原子切换；`chunk_embeddings` 映射同步替换为新 `index_version`。
- **重建不改变事实**：不修改 `sources/artifacts/parse_versions/parse_units/evidence_span/sessions/claims/citations/receipts`；不改变旧引用；仅重建派生层。
- **保留旧索引**：新索引构建并校验通过前，旧 FTS/FAISS 继续服务；切换写 `meta.index_version` 与回执；失败保留旧索引并报错。
- **重建触发**：解析新增/切换 `current_parse_id`、chunk 规则或分词配置变更、embedding 模型/版本变化、索引损坏、从备份恢复后。

### 5.2 FTS5 重建

```sql
-- 全量重建外部内容表（在 chunks 填充/修复后执行）
INSERT INTO chunks_fts(chunks_fts) VALUES('rebuild');
-- 校验：行数与检索冒烟
SELECT count(*) FROM chunks;
SELECT count(*) FROM chunks_fts;
SELECT rowid, bm25(chunks_fts) AS s FROM chunks_fts WHERE chunks_fts MATCH 'MEA OR flooding' ORDER BY s LIMIT 5;
```

### 5.3 FAISS 重建

1. 读取当前 `current_parse_id` 的 chunks（按 `role/section_type/ocr` 过滤规则与分词/切块版本固定），校验数量与 chunk_uid 唯一。
2. 用固定版本 bge-m3 生成归一化向量（1024 维），写入 `IndexFlatIP`（需要时可切换 HNSW，但索引类型/参数记入 `meta.json`）。
3. 写入临时目录：`index.faiss`、`id_map.json`（`vector_id → chunk_uid`）、`meta.json`（模型、版本、维度、度量、ckpt/parse 版本、chunk 数量、构建时间、`index_version`）。
4. 以新 `index_version` 写入 `chunk_embeddings`（事务）；更新 `meta`；原子替换 `data/faiss/current`（或通过 `meta.index_version` 指针切换）；写 `index` 回执。
5. 校验：FAISS `ntotal = meta.chunk_count = count(chunk_embeddings where index_version=当前)`；抽检 `vector_id` 对应 chunk 存在；检索冒烟；不匹配则回滚到旧索引。

### 5.4 目标 CLI 重建/校验命令

以下为目标 CLI 子命令（实现后提供；当前 v0.1 只有 init/import-zotero/add/status/list/ask/trace/verify/serve，尚无索引重建子命令）：

```powershell
# 重建 FTS5（从 chunks）
uv run python -m co2pr_nb index rebuild --fts --db data\notebook.sqlite
# 重建 dense 索引（bge-m3/FAISS；保留旧索引直至切换成功）
uv run python -m co2pr_nb index rebuild --dense --model bge-m3 --db data\notebook.sqlite --out data\faiss
# 校验计数/映射/检索冒烟
uv run python -m co2pr_nb index verify --fts --dense --db data\notebook.sqlite
```

命令须写回执（`kind=index`，含 `index_version`、模型/版本、chunk 数、耗时、是否切换）；失败时保持旧索引可用。

## 6. 文件系统布局

```text
E:\CO2PR-Notebook\
├── data\
│   ├── notebook.sqlite               # 项目库（v2：22 表）；WAL 临时文件 -wal/-shm
│   ├── sources\<sha>.pdf             # 仅上传副本，按 SHA 内容寻址；Zotero 原件不复制
│   ├── faiss\                        # index.faiss / id_map.json / meta.json（可重建）
│   ├── langgraph-checkpoints.sqlite  # 独立 checkpoint（thread_id=session_id）
│   └── backups\<UTC>\                # 迁移/维护前备份（不入 Git）
├── artifacts\                        # 导入报告、日志、导出、候选结果导出（不入 Git）
│   └── evals\exports\<run_id>\       # 评测候选导出（只含候选侧数据）
├── evals\
│   ├── dev\                          # 开发集问题/标注/manifest（不入 Git）
│   ├── sealed\                       # 封存真值/标注/manifest（运行时不可读；不入 Git）
│   ├── runner\                       # 评测代码（入库）
│   └── runs\<run_id>\                # 本地评测报告/失败清单/回执（不入 Git）
└── docs\                             # 架构、决策、语料、状态（入库）
```

- **原件**：Zotero 路径只读引用（`storage_kind=zotero_path`）；上传副本 `data/sources/<sha>.pdf`；数据库只存 URI 与 SHA。
- **`artifacts/` 目录** 不是 View Artifact 存储：它放导入报告、日志、导出文件；View Artifact 的 JSON 契约存 `output_artifacts` 表（见 [09](09-view-artifacts.md)）。两者同名不同物，文档与代码中必须用 `artifacts/`（文件系统）与 `output_artifacts`（表）区分。
- **`evals/sealed/`** 独立于 `data/`；`data/`、`artifacts/`、`evals/dev`、`evals/sealed`、`evals/runs`、`.env` 不入 Git（`evals/runner/` 代码入库）；PDF/SQLite/API Key 不随仓库分发。
- **checkpoint** 与项目库分离，可单独清理/重建；删除 checkpoint 不丢 `sessions/claims/citations/receipts`。
- **备份**：项目库与 sealed 分别备份；FAISS/FTS 可由重建恢复，但备份时建议同时保留 `data/faiss/meta.json` 以记录版本。

## 7. 访问边界

| 角色/进程 | 可读 | 可写 | 禁止 |
| --- | --- | --- | --- |
| Runtime / 工具 | 项目库业务表、FTS5/FAISS（经工具）、按 artifact SHA 定位的原件（只读） | 通过工具写 `sessions/claims/citations/retrieval_log/receipts/tool_calls/output_artifacts` | 改原件/Zotero；改 `parse_*`/`evidence_span` 历史；读 `evals/sealed`；写 `science_*` 原值；任意 SQL/路径/URL |
| 导入/解析 | Zotero（`immutable=1` 只读）、原件、项目库 | `sources/artifacts/artifact_source/parse_versions/parse_units/pages/chunks/receipts` | 写 Zotero；改原件字节；写 sealed；把 PDF 塞 BLOB；未校 SHA 导入 |
| 数值工具 | `science_run/science_source/science_observation` 的可见行、证据/来源 | 运行输出经 `output_artifacts`/`receipts`；`forecast.score` 显式读真值窗口 | 预测/比较读未来行；把真值写入 prompt/索引；把作者报告值/数字化点当原始观测 |
| Artifact 服务 | `output_artifacts`、证据/运行结果（经工具）、回执 | `output_artifacts` 新 revision、`receipts`、`tool_calls` | 接收 LLM 自由数值；改旧 revision；读 sealed；绕过工具直接算权威值 |
| 评测 runner | 候选导出、`evals/dev`/`evals/sealed`（仅 runner 进程）、manifest | `evals/runs/`、报告/回执 | 写运行时库；把真值/标注放进 prompt；改 sealed；用 sealed 调参；上传 LangSmith |
| LangSmith | 仅 dev 运行的必要 trace/片段 | trace、dev experiments | 接收整篇 PDF、Zotero 整库、sealed 问题/真值/标注；作为事实源 |
| LangGraph checkpoint | 会话执行状态 | Runtime 读写 | 当作业务事实源；存 sealed；替代 `sessions/claims/citations/receipts` |
| 人（UI/CLI） | 经 API 的可见数据 | 标注/决策/`human_reviews`/表单 | 静默改原件/真值/历史回执；绕过审计 |

执行约束：Runtime/工具通过 allowlist 工具访问数据，不直接连 SQLite 或文件；原件只按 artifact 登记的 SHA 访问；`/pdf/<sha>` 只按 DB artifact 查找并支持 Range；sealed 目录使用独立账户/ACL，运行时进程无读权限；部署/测试需验证 Runtime 进程读 sealed 被拒绝。LangSmith 与 checkpoint 均非事实源：观测失败或 checkpoint 丢失不影响本地证据链、回执与评测结论。

## 8. 迁移、备份、回滚与一致性校验

### 8.1 v1 → v2 迁移

- 迁移脚本（目标实现）位于 `scripts/migrations/`，版本化、可重复执行（幂等）；执行前必须备份。
- 迁移步骤：备份项目库 → 校验 `PRAGMA integrity_check` → 在事务中新增 22 表结构/补列 → 回填 `artifact_source`（由 `artifacts.source_id/role/storage_uri`）→ 由现有 `citations` 生成 `evidence_span`（先重算 SHA、重读页文本、校验 quote 为精确子串；失败的引用保留为 legacy 并在迁移报告列出，不伪造）→ 现有 `chunks` 补齐 `chunk_kind/role/ocr` 等列（Poppler 文本块归为 `text`）→ 写迁移回执 → 设置 `meta.schema_version=2`。
- `parse_units` 不伪造：由 MinerU 重解析生成新的 `parse_versions`/`parse_units`；此前旧 chunks 继续服务；重解析切换 `current_parse_id` 后重建 FTS/FAISS。`chunk_embeddings` 由新索引重建生成。
- 旧 `data/notebook.sqlite` 保留备份；旧引用保持可解析；`sqlite3 .schema`/迁移日志/回执可审计。

### 8.2 备份

- 备份对象：项目库（在线 backup API 或 `VACUUM INTO`，需处理 WAL）、`data/sources/` 上传副本（可选，若原件可重新获取）、`data/faiss/meta.json`、`evals/sealed`（独立加密/权限备份）、迁移脚本与版本。
- 备份位置：`data/backups/<UTC>/`（不入 Git，限制访问）；至少覆盖：迁移前、批量导入/重解析前、模型/索引大版本切换前；备份后校验哈希与 `integrity_check`。
- 不把 `evals/sealed` 与运行时库混在同一备份目录权限下；sealed 备份与恢复由评测维护者单独执行。

### 8.3 回滚

- 迁移/升级失败：停止写入，保留失败现场，恢复备份库；重建 FTS/FAISS；删除/忽略不完整新版本索引；记录回滚回执与原因。
- 解析/索引回滚：`artifacts.current_parse_id` 指回旧版本或保留旧索引；旧版本与旧证据始终保留。
- 回滚不修改 sealed；封存集与版本独立；回滚后重新运行 dev 验证，sealed 仅在候选重新冻结后按协议运行。

### 8.4 一致性校验

| 检查 | 方法 | 处理 |
| --- | --- | --- |
| 库完整性 | `PRAGMA integrity_check`、`PRAGMA foreign_key_check` | 失败则修复/回滚；记录回执 |
| 计数一致 | `sources/artifacts/chunks` 与导入报告；`chunks` 与 `chunks_fts`；FAISS `ntotal` 与 `chunk_embeddings` 当前索引 | 不一致重建派生层；事实表异常查备份 |
| 证据可回查 | 每条 `evidence_span.quote` 是所引页/单元/块精确子串；`quote_sha256` 匹配；`bbox` 在页内；抽样/全量 `verify` | 不自动改 quote；失败标 `legacy`/人工复核 |
| 引用完整 | 每条 `citation.evidence_id` 存在；claim 至少一条有效 citation；`sessions.status` 与 note 一致 | 修复引用关系前先查回执；不伪造 |
| 原件 SHA | 抽样/全量重算 `artifacts.sha256`；读 `storage_uri` | 不匹配报 `sha256_mismatch`；不静默换源 |
| 输出工件 | 重算 `data_hash`；解析 `provenance`；`evidence_ids/run_ids` 存在；`flint_version` 记录 | 失败工件不渲染为权威；重算/重建 revision |
| 回执 | `payload_sha256` 重算；回执链/工具调用配对；langsmith 字段只作关联 | 不一致标记并追查写入路径 |
| 隔离 | 确认 sealed 不在项目库/索引/日志/LangSmith；Runtime 读 sealed 被拒绝 | 立即修复权限/代码边界 |
| 规模检查 | 146 篇/3,035 页/13,398 chunks 等基线与新增 SI、源表、运行观测数量分别统计 | 报告中分别列出，避免混算 |

修复规则：派生层（FTS/FAISS/pages/chunks）可重建；证据、回执、历史解析不自动改写；发现残缺以回执与人工复核记录，必要时回到备份/旧版本。

## 9. 当前状态（v0.1）

当前 `data/notebook.sqlite` 为 `schema_version=1`，共 **11 个常规表 + 1 个 FTS5 虚表**：`meta`、`sources`、`artifacts`、`parse_versions`、`pages`、`chunks`、`chunks_fts`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`。已导入 146 篇 Zotero 正文、3,035 页、13,398 chunks；SHA 146/146 一致；原文路径只读、不存 BLOB；Poppler 解析；FTS5/BM25；trace/verify；7 个单元测试。详见 [../../status.md](../../status.md)。

| 目标 v2 表/字段 | 当前 v0.1 | 差距 |
| --- | --- | --- |
| `meta` | 有，`schema_version=1` | 未迁到 v2 |
| `sources` | 有 | 字段基本齐备；SI/源表来源未导入 |
| `artifacts` | 有 | 缺 `kind/media_type/version/license/source_ref`；仅正文 main；无 SI/源表/图 |
| `artifact_source` | 缺 | 多来源/多角色关联未落表 |
| `parse_versions` / `pages` / `chunks` / `chunks_fts` | 有（Poppler、页文本、段落块） | 无 `parse_units`/bbox/表格/图注/公式/OCR；chunk 无 section_path/role/overlap 等 |
| `parse_units` | 缺 | MinerU 未接入；结构单元未落表 |
| `chunk_embeddings` / FAISS | 缺 | bge-m3/FAISS 未实现；无 `data/faiss/` |
| `evidence_span` | 缺 | quote/page/chunk 存在 `citations` 中；无独立 span/bbox/locator |
| `sessions/claims/citations/retrieval_log/receipts` | 有 | 缺 `evidence_id`、`tool_calls`、`human_reviews`、`trace_id/langsmith_run_id` 等；回执仅 `source_import/ask` |
| `tool_calls` / `human_reviews` | 缺 | 工具级审计与人工复核流未实现 |
| `science_run/science_source/science_observation` | 缺 | 数值/运行时序未实现 |
| `output_artifacts` | 缺 | View Artifact/Flint 未实现 |
| checkpoint / sealed | 缺 | 无 LangGraph checkpoint；无 `evals/` 冻结集/sealed |
| v2 迁移/备份/校验脚本 | 缺 | 无迁移脚本、索引重建命令、一致性检查流程 |

## 10. 验收

1. 从 v0.1 备份可成功迁移到 `schema_version=2`：22 表存在、外键与 `CHECK` 生效、`artifact_source` 与 `evidence_span` 回填可审计；迁移失败可恢复备份；旧引用仍可回查旧 `parse_id`。
2. 146 篇正文及新增 SI/源表/图的 `artifacts` 含 `role/kind/media_type/version/license/source_ref/storage_kind/storage_uri`；同一 SHA 多来源写入 `artifact_source`；原件不存 BLOB；SHA 抽样/全量复核通过。
3. MinerU 解析生成 `parse_versions/parse_units`（section/paragraph/table/table_cell/figure_caption/equation、bbox/section_path/order/char），Poppler 回退可用；重解析只新增版本，旧 `evidence_span/citations` 仍指向旧 `parse_id`。
4. `evidence_span` 的 locator/page/char/bbox/quote/quote_sha256 可回查；`citations` 经 `evidence_id` 绑定；`verify` 通过/失败原因明确；低文本/OCR warning 可见。
5. FTS5 与 FAISS 均可从 `chunks`/当前 parse 版本重建，计数与 `chunk_embeddings` 映射一致；重建期间旧索引可用；`index rebuild/verify` 目标命令可用并写回执。
6. `science_*` 保留 raw/canonical/unit/missing/as_of/delay 语义；`run.query` 只返回可见行；真值窗口仅 `forecast.score` 读取；预测/比较/评分落 `output_artifacts` + `receipts`。
7. `output_artifacts` 支持 7 类工件、稳定 `artifact_id` 与单调 `revision`、`data_hash` 可重算；旧 revision 不可变；数据来自工具；revision 与 provenance 完整。
8. 文件布局符合第 6 节；`data/`、`artifacts/`、`evals/dev`、`evals/sealed`、`evals/runs`、`.env` 不入 Git（`evals/runner/` 代码入库）；sealed 与 checkpoint 独立；运行时读 sealed 被拒绝；LangSmith/checkpoint 不承载业务事实。
9. 备份、回滚、一致性校验流程可执行并留下回执；`evals/sealed` 与项目库分离备份；异常（SHA 不符、缺页、索引不一致、工件哈希不符）均有明确状态与人工处理路径。
