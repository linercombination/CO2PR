# 功能架构 08：数据与契约

日期：2026-12-31  
状态：✅ 文献/会话/回执表已实现；⬜ 运行/观测表、评测隔离库、tool_calls/checkpoints、迁移/备份为规划。  
对应流程图：**C（SQLite 文献、运行、证据）**及所有功能的存储/接口契约。  
整体关系：见 [../overall.md](../overall.md)；文献 [02](02-literature-evidence.md)；数值 [05](05-numeric-analysis.md)；评测 [07](07-evaluation.md)。

## 1. 存储总体

```text
E:\CO2PR-Notebook\
├── data/
│   ├── notebook.sqlite          # 项目运行时库（文献/解析/检索/会话/回执 + 未来运行/观测）
│   ├── notebook.sqlite-wal/shm  # SQLite WAL（本机临时）
│   └── sources/<sha>.pdf        # 仅上传副本（按 SHA 内容寻址）
├── artifacts/                   # 导入报告、日志、导出、图表、workspace 截图（Git 忽略）
├── evals/（规划，不入 Git）      # 封存真值/人工标注/评测输出（与运行时库隔离）
└── docs/                        # 架构、决策、语料、路线（Git 跟踪）
```

- **原件**：Zotero 路径只读引用（`storage_kind=zotero_path`）或上传副本（`file_path`，`data/sources/<sha>.pdf`）；DB 不存 BLOB。
- **运行时库**：单文件 SQLite，WAL；一个项目一个库；`PRAGMA foreign_keys=ON`。
- **评测真值**：独立目录/库；不进运行时库；运行时进程不可读。
- **外部只读**：Zotero `zotero.sqlite`（`mode=ro&immutable=1`）；DeepSeek 可选（只经模型网关）。

### 1.1 存储选型：数据库 + 文件系统混合（不是二选一）

| 数据 | 主存储 | 数据库里的内容 | 原因 |
| --- | --- | --- | --- |
| 文献/作者/年份/期刊/DOI/摘要/筛选/标签 | **SQLite**（`sources`） | 全部结构化字段 | 需要事务、外键、去重、过滤、联表、版本/状态 |
| 原件 PDF / SI / 源表 / 图表原图 | **文件系统/对象存储** | `artifacts` 只存 `sha256`、大小、类型、角色、路径/URI、来源、许可、解析版本 | 文件大（146 篇 594.6 MB，未来 SI/源数据更多）；浏览器 Range 读取；备份/迁移/去重/权限；不把 BLOB 塞进 SQLite |
| 解析页文本/块/证据锚点 | **SQLite**（`pages/chunks/evidence_span`） | 派生文本 + 页/字符区间 + 版本 | 可重建、可检索、可回查；不是原件 |
| 全文检索/重排候选 | **SQLite FTS5** | `chunks_fts` + BM25 | 单机零依赖；评测后再考虑向量/外部索引 |
| 会话/claims/citations/回执 | **SQLite** | 状态与引用关系 | 可追溯、可复现；回执必须与数据同库/同事务语义 |
| 运行/观测（原始值、规范值、缺失） | SQLite（MVP）→ 大时序可加 Parquet | `science_run/observation/source`（规划） | 原值/单位/物理行/缺失需关系约束；超大时序文件放文件系统、DB 存索引 |
| 模型/图表/导出/日志 | **文件系统**（`artifacts/`） | 元数据、哈希、参数、回执 | 二进制产物与数据版本绑定；不把大文件塞库 |
| 评测真值/人工标注 | **独立受保护库/目录** | 不进入运行时库 | 运行时/检索/模型不可读；隔离防泄漏 |

**为什么不“全用文件系统”**：旧仓库的 PaperStore 用 `record.json` + metadata 快照 + 报告文件保存文献与元数据；这种方式适合早期文件归档、可读性好，但当文献/SI/源表/筛选/会话/回执增多时，跨文件关联、事务、去重、版本/状态查询、并发与一致性都要自己实现，容易出现“CSV/JSONL/Zotero/PaperStore 各存一份、对不上”的问题。

**为什么不“全塞数据库”**：把 594.6 MB（还会增长）的 PDF/SI/原始表作为 BLOB 放进 SQLite，会让库膨胀、备份/恢复/vacuum 变慢、WAL/并发压力变大，也无法高效支持浏览器分页读取与文件级替换；大文件更适合内容寻址的文件系统/对象存储，数据库只做索引与关系。

**当前落地**：新项目已经是混合存储——`data/notebook.sqlite` 存结构化数据/索引/会话/回执；原始 PDF 留在 Zotero 路径或上传副本 `data/sources/<sha>.pdf`，DB 只记路径+SHA。旧仓库 PaperStore 是 filesystem-first 的历史实现，不再作为新项目的主存储。

**后续规模化**：单机 MVP 继续 SQLite；当出现多用户/Go 平台/并发写/跨项目查询时迁 PostgreSQL（结构化记录）+ 文件系统/对象存储（大文件），保持“一份事实源”：数据库不存原件、文件系统不存关系。

## 2. 当前表（文献路径，已实现）

```mermaid
erDiagram
  sources ||--o{ artifacts : "source_id"
  artifacts ||--o{ parse_versions : "sha256"
  parse_versions ||--o{ pages : "parse_id"
  parse_versions ||--o{ chunks : "parse_id"
  chunks ||--o{ citations : "chunk_uid"
  sessions ||--o{ claims : "session_id"
  claims ||--o{ citations : "claim_id"
  sessions ||--o{ retrieval_log : "session_id"
  sources ||--o{ citations : "source_id"
  sessions ||--o{ receipts : "subject?"
```

| 表 | 关键字段 | 不变式/说明 |
| --- | --- | --- |
| `meta` | key/value | schema_version、created_at |
| `sources` | source_id PK · record_id · zotero_item_key · title · authors · year · venue · doi · abstract · url · item_type · decision · reason · reading_scope · tags · metadata_source | 缺失留空；不猜 DOI/作者；更新时间戳 |
| `artifacts` | sha256 PK · source_id FK · filename · role · size_bytes · storage_kind · storage_uri · current_parse_id · added_at | 原件字节 SHA-256；当前解析版本；路径只读 |
| `parse_versions` | parse_id PK · sha256 · parser · parser_version · config_hash · status · page_count · pages_with_text · low_text_pages · warnings · created_at | UNIQUE(sha256, parser, parser_version, config_hash)；不可改；failed 可重试 |
| `pages` | (parse_id, page) PK · text | 清理后的页文本；char 位置基准 |
| `chunks` | id · chunk_uid UNIQUE · parse_id · sha256 · source_id · page · char_start · char_end · ordinal · text | 切片=页文本精确区间；跳过参考文献；FTS 源 |
| `chunks_fts` | 虚拟表 FTS5（text） | 外部内容表；porter unicode61；触发器同步 |
| `sessions` | session_id PK · question · scope(label) · mode · model · status · answer · created_at | 只追加；状态语义见 03 |
| `claims` | claim_id PK · session_id · ordinal · text · verification | `extracted`/`machine`；无引用不落为 claim |
| `citations` | citation_id PK · session_id · claim_id · chunk_uid FK · ordinal · quote · page · sha256 · source_id · score · UNIQUE(session,ordinal) | quote 必须精确子串；版本固定 |
| `retrieval_log` | (session_id, chunk_uid) PK · rank · score · matched_terms | 召回候选留痕 |
| `receipts` | receipt_id PK · kind · subject · payload_json · payload_sha256 · created_at | 追加；同内容幂等 |

## 3. 规划新增表（数值/运行/评测/工具）

### 3.1 运行与观测（与 05 对应）

| 表 | 关键字段 | 约束 |
| --- | --- | --- |
| `science_run` | run_id PK · study/doi · record_id? · condition_key · control · device · product · sha256→artifacts · time_column · value_column · input_unit · group_key · created_at | 身份明确；同 SHA 同运行幂等；不同工况分开 |
| `science_source` | run_id · uri · locator · PK(run_id,uri,locator) | 多来源；保留原始定位 |
| `science_observation` | run_id · physical_row · t · raw_value · value · missing · PK(run_id,physical_row) · UNIQUE(run_id,t) | 原值不覆盖；缺失不填补；t 严格递增 |
| `forecast_result` | prediction_id PK · run_id · as_of · delay · window · model · model_version · input_hash · raw_values_json · clipped_values_json · status · created_at | 原始/裁剪分开；不读真值 |
| `comparison_result` | comparison_id PK · window · run_ids_json · summary_json · status · created_at | 同窗；覆盖/差异；不排名 |

### 3.2 会话/工具/回执增强

| 表 | 用途 |
| --- | --- |
| `tool_calls`（规划） | session_id · turn · tool · version · args_json · status · result_ref · receipt_id · duration_ms |
| `checkpoints`（规划） | session_id · step · state_json · created_at（长任务恢复；当前无） |
| `human_reviews`（规划） | target_ref（claim/result）· reviewer · verdict · reason · created_at |

### 3.3 评测库（独立，不入 `notebook.sqlite`）

| 表/文件 | 内容 |
| --- | --- |
| `eval_questions` | 问题/任务、范围、期望要点、必引证据、可接受引用、禁止声明 |
| `eval_truth` | 封存真值/答案要点/数值真值 |
| `eval_labels` | 人工标注（标注者/时间/标准/争议） |
| `eval_runs` / `eval_results` | 候选版本、指标、失败清单、样本数/分母 |

## 4. ID、哈希与版本契约

- `artifact.sha256`：原件字节 SHA-256；任何时间/位置变化都不影响身份。
- `parse_id = p_ + hash(sha256, parser, parser_version, config_hash)`：同配置幂等；解析升级新增版本，不删旧版本。
- `chunk_uid = sha[:12]:p{page}:{char_start}-{char_end}`：同解析版本稳定；`evidence`/`citation` 引用不变。
- `session_id`：`s_` + UTC 时间 + 随机；`citation_id`/`claim_id` 会话内序号。
- `receipt_id = r_ + hash(kind, subject, payload)`：追加式；`payload_sha256` 校验内容。
- 数值 `run_id`：显式稳定标识；不得自动合并/重命名；物理行号保留。
- 版本字段：`meta.schema_version`；未来表变更写迁移脚本；不原地破坏旧表；旧引用仍可解析（保留旧 parse/run 版本）。

## 5. 访问与权限（设计约束）

| 角色 | 可读 | 可写 | 禁止 |
| --- | --- | --- | --- |
| Runtime/工具 | 项目库（文献/解析/会话/运行） | 会话/claims/citations/回执/运行结果（经工具） | 评测真值；Zotero 原库；原始文献 |
| 导入/解析 | Zotero 只读、原始 PDF、项目库 | sources/artifacts/parse/pages/chunks/receipts | 改原件；改 Zotero；改评测真值 |
| 评测 runner | 导出的结果/回执 + 封存真值/标注 | 评测库/报告 | 写运行时库；进入模型上下文 |
| 人 | 全部（本机） | 标注/决策/文档 | 未经记录地改真值/原始文献 |

## 6. 当前状态与迁移注意

- 当前 schema_version=1；已有 `data/notebook.sqlite` 含 146 篇导入数据与会话/回执；新增表需向后兼容迁移（不改现有列语义）。
- 当前没有 `science_*`、`tool_calls`、`checkpoints`、`human_reviews`、评测表；这些为规划。
- 迁到新 schema 时：先备份 DB；执行迁移脚本；验证 `sources/artifacts/chunks/citations` 数量与关键不变量；旧回执保留。
- 不要把 `data/`、`evals/`、`artifacts/` 提交 Git；只提交 schema/迁移/文档。
