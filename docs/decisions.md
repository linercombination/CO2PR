# 决策记录（最终方案）

日期：2026-12-31  
状态：**最终决策**（D-001…D-014 已定；最终方案不按阶段裁剪）；本文件是开发、评审与验收的依据。  
关联：[架构索引](architecture/README.md)、[整体架构](architecture/overall.md)、[最终模块实现表](implementation/final-module-implementation.md)、[模块复用/二开总表](implementation/module-reuse-matrix.md)、[语料与来源](sources.md)、[后续扩展与非目标](roadmap.md)。

## 1. 决策总览

本文件固定项目的范围、数据边界、解析/存储/检索/答案/核验方案与技术栈。每条决策按“决策—理由—边界/代价—关联文档”记录；描述的是**最终目标方案与实现契约**，作为开发与验收依据；验收条件与风险见 [acceptance.md](acceptance.md)，阶段实施与进度 checkbox 见 [phased-acceptance.md](phased-acceptance.md)。实施优先级（非进度）：首期先交付 NotebookLM 类文献证据问答（P0–P6），时序预测与 View Artifact 后置（P7–P8）；后置不删除最终范围与验收条件。

![决策落点：整体架构](architecture/diagrams/overall.png)

```mermaid
flowchart TB
  subgraph S1["范围与边界"]
    D001["D-001 单一仓库与最终架构"]
    D002["D-002 语料：146 篇已核验正文"]
    D003["D-003 原件只引用、上传才复制"]
    D009["D-009 非目标与架构边界"]
  end
  subgraph S2["解析、存储与检索"]
    D004["D-004 MinerU 主解析 + Poppler 回退"]
    D005["D-005 SQLite + FTS5 + FAISS + 文件系统"]
    D011["D-011 数据库 + 文件系统混合存储"]
    D006["D-006 混合 RAG：BM25 + dense + RRF + rerank + MMR"]
    D014["D-014 RAG 最终方案"]
  end
  subgraph S3["答案、证据与核验"]
    D007["D-007 evidence 默认 + DeepSeek claims 受约束"]
    D008["D-008 寻踪与核验"]
  end
  subgraph S4["技术栈与文档"]
    D010["D-010 整体 + 功能 01–10 + implementation + 图 + 阶段验收 + API 契约"]
    D012["D-012 最终技术栈"]
    D013["D-013 Flint 渲染 View Artifact"]
  end
  D001 --> D002 --> D003 --> D004 --> D005 --> D006 --> D014
  D005 --> D011
  D006 --> D007 --> D008
  D012 --> D004
  D012 --> D006
  D012 --> D013
  D010 --> D012
  D009 -. 约束 .-> D006
  D009 -. 约束 .-> D007
```

| 编号 | 主题 | 决策落点 |
| --- | --- | --- |
| D-001 | 仓库 | 本仓库为唯一开发与验收来源；一套最终架构与一套实现 |
| D-002 | 语料 | 146 篇 Zotero 已核验正文；metadata 不补造 |
| D-003 | 原件 | 只引用 Zotero 路径，上传才复制；不存 BLOB |
| D-004 | 解析 | MinerU 主解析 + Poppler 回退；parse_units 版本化 |
| D-005 | 存储 | SQLite + FTS5 + FAISS + 文件系统；首期 18 表，P7 数值扩展修订终态表数 |
| D-006 | 检索 | 混合 RAG：BM25 + bge-m3/FAISS + RRF + reranker + MMR + evidence_span |
| D-007 | 答案 | evidence 默认；DeepSeek claims 受证据约束 |
| D-008 | 寻踪 | claim → citation → evidence_span → SHA → source；trace/verify |
| D-009 | 边界 | 非目标与“不做什么” |
| D-010 | 文档 | 整体 + 功能 01–10 + implementation + 图 + 阶段验收 + API 契约；设计不按阶段裁剪 |
| D-011 | 混合存储 | 数据库存关系、文件系统存原件；sealed 独立 |
| D-012 | 技术栈 | Open Notebook 二开 + FastAPI + LangGraph + MinerU + LangSmith/Ragas |
| D-013 | 图表 | microsoft/flint-chart（MIT）渲染 View Artifact |
| D-014 | RAG | 最终混合 RAG 方案（设计不按阶段裁剪） |

## D-001 单一仓库与最终架构

- **决策**：以 `E:\CO2PR-Notebook` 作为唯一开发、文档与验收仓库，只维护一套最终架构文档和一套实现；原始 PDF 与 Zotero 原位保留、只读引用。
- **理由**：项目需要与最终方案一致、可复现的文档与实现；统一仓库、统一事实源与证据口径，避免多套台账/表结构之间产生矛盾，也便于从文献证据闭环扩展到完整科研智能体。
- **边界/代价**：所有新功能、文档、数据与验收都在本仓库进行；原始文献、导入台账与 Zotero 只读引用，不改写、不删除、不复制（上传除外）；未经核验的资料不作为回答证据或验收结果。
- **关联**：[README](../README.md)、[sources.md](sources.md)、[acceptance.md](acceptance.md)、[data/README.md](../data/README.md)。

## D-002 语料：Zotero 已核验的 146 篇正文

- **决策**：语料为 Zotero 中 146 条 `CO2PR` 保留文献的已核验正文 PDF；metadata 读 Zotero 只读库与 `mapping/screening/results` 台账；`results.jsonl` 的 `pdf_sha256` 作为导入校验；缺失 metadata 留空（DOI 21 篇、摘要 2 篇），不猜。SI、源表、图作为独立 artifact 扩展（`role=si/source_data/figure`），不混入正文。
- **理由**：146 篇是已完成正文核验、来源可追溯的子集，SHA 146/146 与台账一致；保留稳定语料才能对比解析、RAG 与评测改动；补造 DOI/作者会污染证据链与引用卡片。
- **边界/代价**：存在获取偏差（exclude/pending 与未取得 PDF 的文献不在库）；语料以英文正文为主，索引以正文为主；SI/源表/图注依赖 MinerU 解析后按 role 纳入。
- **关联**：[sources.md](sources.md)、[02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)、[acceptance.md](acceptance.md)。

## D-003 原件只引用、上传才复制

- **决策**：Zotero 导入的原件只记录绝对路径 + SHA-256，读取/核验时重算 SHA-256；只有上传或外部引入的文件才复制到 `data/sources/<sha>.pdf`；SQLite 不存 PDF BLOB；任何流程不改写原件、不写 Zotero。
- **理由**：避免 594.6 MB 双份原件与版本漂移；SHA 内容寻址保证身份不随路径变化；文件移动/缺失可由 `verify` 显式发现，而不是悄悄换成别的文件。
- **边界/代价**：Zotero 存储位置变化或文件丢失会导致来源不可用（`verify` 报 `source_file_missing`）；本机绝对路径绑定，换机需重新映射或使用上传副本；原件版权仍归出版方/获取台账。
- **关联**：[sources.md](sources.md)、[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[data/README.md](../data/README.md)。

## D-004 解析：MinerU 主解析 + Poppler 回退

- **决策**：最终解析采用 **MinerU 主解析 + Poppler 回退/基线**。MinerU 产出 `parse_units`（section/paragraph/table/table_cell/figure_caption/equation）及 page/bbox/section_path，覆盖正文、SI、表格、图注与 OCR；Poppler 保留为失败回退、纯文本基线与 `verify` 重抽页校验；MinerU 在独立 Python 3.12 环境以子进程运行；重解析只新增 `parse_versions`，不删除旧版本与旧引用。此决定覆盖此前“暂不上 MinerU/OCR”的旧决定。
- **理由**：表格单元、图注、公式与 bbox 是“可回查”和 SI/数值分析的基础，Poppler 页文本给不了；独立环境避免 MinerU 依赖与主后端冲突；版本化保证旧 citation 仍可解析。
- **边界/代价**：MinerU 模型/依赖体积、CPU 耗时与 Windows 适配需实测；OCR 结果标记可信上限；图内数值不靠 OCR 猜；Poppler 仅作回退/基线，`parse_units` 与 bbox 由 MinerU 提供。
- **关联**：[02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)、[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[10 RAG 最终方案](architecture/functional/10-rag-pipeline.md)、[module-reuse-matrix](implementation/module-reuse-matrix.md)。

## D-005 存储：SQLite + FTS5 + FAISS + 文件系统

- **决策**：结构化事实写 `data/notebook.sqlite`；FTS5 作稀疏索引；FAISS 存 bge-m3（1024 维）向量且可重建；原件留文件系统；LangGraph checkpoint 用独立 `data/langgraph-checkpoints.sqlite`；sealed truth 独立于 `evals/sealed`，不进运行时库。当前目标表 22 张（待 P7 按 run+series 修订）：`meta`、`sources`、`artifacts`、`artifact_source`、`parse_versions`、`parse_units`、`pages`、`chunks`、`chunks_fts`、`chunk_embeddings`、`evidence_span`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`、`tool_calls`、`human_reviews`、`science_run`、`science_source`、`science_observation`、`output_artifacts`。首期只建前 18 张文献/共享表；P7 按 run+series 冻结新增 `science_series` 等数值表并修订终态表数（见 [阶段验收](phased-acceptance.md) P7）。
- **理由**：SQLite 提供事务/外键/联表/版本与去重；FTS5 对精确术语、数字、缩写强；FAISS 补语义/跨语言召回且可重建；大文件不进库，Range 读取、备份与替换更简单。
- **边界/代价**：SQLite 单机规模；FAISS 与 SQLite 映射必须一致；首期 18 表、P7 数值扩展后的终态表按版本化迁移管理（表数以 P7 冻结契约为准）；原件与数据库靠 SHA 绑定，换机/缺文件需显式处理；规模化时按 roadmap 迁移 PostgreSQL/对象存储/HNSW。
- **关联**：[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[data/README.md](../data/README.md)、[acceptance.md](acceptance.md)、[D-011 混合存储](#d-011-混合存储数据库--文件系统)。

## D-006 检索：最终混合 RAG

- **决策**：结构 chunk 约 250–450 词（表格/图注独立，重叠约 40 词）→ metadata filter（scope/role/decision/year/venue/section_type/OCR）→ FTS5 BM25 top 100 + bge-m3/FAISS dense top 100 → RRF（k=60，初始 0.5/0.5）→ bge-reranker-v2-m3 top 40 → 去重/每篇≤3/MMR（λ=0.7）/多篇题每篇≥1 → 父块/章节/页扩窗 + `evidence_span` → 6–8 条证据/约 4–6k tokens。`plan_query` 用规则 + LLM 做语言/意图/数值时长约束/中英改写/子查询，LLM 失败回退别名表；数值/时长/趋势/比较路由 `run.query/forecast/compare` + View Artifact，不交给 LLM。
- **理由**：英文论文 + 中文提问，BM25 抓精确术语/数字，bge-m3 抓语义/跨语言；RRF 不依赖分数标定；cross-encoder 重排提高引用精度；每篇上限 + MMR + 多篇覆盖避免单篇占满；`evidence_span` 让每条证据可回查。
- **边界/代价**：bge-m3/reranker 的 CPU 延迟与模型版本需入回执；RRF 权重以开发集评测为准，不用测试集调参；稠密召回与 rerank 的启用/参数由开发集指标与预算决定。
- **关联**：[10 RAG 最终方案](architecture/functional/10-rag-pipeline.md)、[02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)、[D-014 RAG 最终方案](#d-014-rag-最终方案)、[module-reuse-matrix](implementation/module-reuse-matrix.md)。

## D-007 答案：evidence 默认 + DeepSeek claims 受约束

- **决策**：答案默认 `evidence` 模式（离线原文摘录，不调用 LLM）；可选 DeepSeek 归纳，仅接收问题与限定的证据窗口（6–8 条/约 4–6k tokens），输出 `claims[{text,evidence_ids}]` + `unsupported[]`；只接受上下文给出的 `evidence_id`，无效 claim 丢弃、无有效 claim 回退 evidence 摘录或 abstain；不引用外部知识、不把单次实验普适化、按问题语言回答；失败/未配置 Key 自动回退并写 `note`。DeepSeek 只做 query planning 与 evidence-grounded synthesis，不选证据、不算数值、不读 sealed 真值。
- **理由**：离线可用、可复现；引用是强约束而非装饰；LLM 归纳提高可读性，但不牺牲可回查性；把“选证据”留给确定性检索，避免模型偏好污染证据集。
- **边界/代价**：`evidence` 模式是英文原文摘录，不是中文综述；LLM 模式质量依赖模型、有调用成本与延迟；引用存在不等于语义正确（`interpretation_verified` 默认 false）；两种模式与校验/回退须严格执行。
- **关联**：[02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)、[10 RAG 最终方案](architecture/functional/10-rag-pipeline.md)、[06 寻踪、回执与核验](architecture/functional/06-provenance-receipts.md)、[acceptance.md](acceptance.md)。

## D-008 寻踪与核验：引用必须能重算回原件

- **决策**：每条 claim 绑定 `citation → evidence_span → chunk/parse_unit → parse_version → artifact SHA → source`；持久化 `sessions/claims/citations/retrieval_log/receipts`（目标含 `tool_calls/human_reviews`）；`trace` 输出完整链；`verify` 重算原件 SHA-256、重读存储页文本、重抽页并核对 quote/bbox/page；低文本/OCR 给 warning；回执追加写并记录版本/参数/哈希与 LangSmith run id；人工复核写 `human_reviews`。
- **理由**：结论要能回到原件字节与具体位置；重解析/换索引不能改旧引用；回执让检索、模型与参数可复现；LangSmith 只做旁路 trace，本地证据链与回执才是权威。
- **边界/代价**：`verify` 需读原件并重抽页，批量较慢；引用只证明“这段文本出现在该页”，不证明作者结论正确或跨实验适用；人工复核通过表单/API 写入 `human_reviews`。
- **关联**：[06 寻踪、回执与核验](architecture/functional/06-provenance-receipts.md)、[02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)、[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[acceptance.md](acceptance.md)。

## D-009 非目标与架构边界

- **决策（不做什么）**：
  1. 不做通用 ReAct 自主 agent：检索、工具与循环由 LangGraph 显式节点、预算与停止条件控制，不让 LLM 自由决定下一步或选证据；
  2. 不让 LLM 算数/读真值：数值、趋势、比较、评分由 `run.query/forecast/compare` 等确定性工具完成，输出 View Artifact；LLM 不读 sealed truth、不读整库；
  3. 不用黑盒 RAG 框架或纯向量 RAG 当核心：检索/融合/重排/证据链自研可审计，向量只作为混合检索的一支；
  4. 不把整篇 PDF/SI 外发：模型与 LangSmith 只接收问题、限定证据窗口与必要片段；
  5. 不用测试集调参：30–50 条冻结问题按开发/测试划分，LangSmith 只做观测与开发集，最终测试在本地 sealed 只评不调参；
  6. 不做 CO₂RR 预训练时序模型与 RUL/失稳风险：无公开 CO₂RR 预训练模型，失效标签/事件定义不足；不把运行时长、计划结束或数据中断当失效，不把电池退化（F0588）、航空 RUL（F0664）的代码与结论直接迁移为 CO₂RR 结论；
  7. 不做多用户/公开部署/多租户、自动写 Zotero、原始文献编辑、通用 PDF 阅读器；
  8. 不把未命中当不存在、不猜 DOI/作者/单位、不把数字化曲线当原始观测。
- **理由**：范围越宽，证据链与评测越难收紧；毕设的核心贡献是可回查的文献证据、防泄漏的数值基线与独立评测，而不是通用 agent 或预测模型刷榜。
- **边界/代价**：非目标不是永久禁止，进入需要触发条件与数据/评测准备（见 [roadmap.md](roadmap.md)）；已定最终范围全部在最终架构内，不按阶段裁剪；阶段实施与验收见 [phased-acceptance.md](phased-acceptance.md)。
- **关联**：[roadmap.md](roadmap.md)、[05 数值分析](architecture/functional/05-numeric-analysis.md)、[07 独立评测](architecture/functional/07-evaluation.md)、[acceptance.md](acceptance.md)。

## D-010 文档结构：整体 + 功能 01–10 + implementation + 图 + 阶段验收 + API 契约

- **决策**：文档结构固定为 `docs/architecture/`（整体 `overall.md` + 功能 01–10 + `diagrams/` 架构图）、`docs/implementation/`（最终模块实现表 S01–S13/R01–R16、模块复用/二开总表）、`docs/acceptance.md`（最终验收与风险）、`docs/phased-acceptance.md`（P0–P8 阶段实施、人工门与动态进度 checkbox；首期 NotebookLM P0–P6、后置时序 P7–P8）、`docs/api-contract.md`（HTTP v1 接口、鉴权、错误与使用案例）、`decisions.md`、`sources.md`、`roadmap.md`；根目录 `README.md`/`AGENTS.md` 为入口与协作规则。每篇功能文档保留可编辑 Mermaid；PNG 统一从 `docs/architecture/diagrams/co2pr-architecture.drawio` 导出。设计文档不按阶段拆分或裁剪，阶段验收计划单列于 `docs/phased-acceptance.md`。
- **理由**：整体/功能/实现/决策/验收分层，读者可从任一入口定位；Mermaid 可编辑、PNG 可用于论文/组会；最终验收集中在 `acceptance.md`，阶段门与人工验收集中在 `phased-acceptance.md`，接口契约与使用案例集中在 `api-contract.md`，进度只在 `phased-acceptance.md` 维护，避免口径分散。
- **边界/代价**：改架构/数据表/接口/选型需同步 `docs/architecture/*`、`docs/implementation/*`、`docs/acceptance.md`、`docs/decisions.md`，并视影响更新 `docs/phased-acceptance.md`、`docs/api-contract.md`；更新 `co2pr-architecture.drawio` 后重新导出对应 PNG；文档量增加，但比多套阶段设计文档更可维护。
- **关联**：[architecture/README.md](architecture/README.md)、[overall.md](architecture/overall.md)、[final-module-implementation.md](implementation/final-module-implementation.md)、[acceptance.md](acceptance.md)、[phased-acceptance.md](phased-acceptance.md)、[api-contract.md](api-contract.md)。

## D-011 混合存储：数据库 + 文件系统

- **决策**：文献、筛选、解析、证据、会话、回执、运行观测与工件元数据进 SQLite；原始 PDF/SI/源表/图表原图/大导出留文件系统，数据库只存 SHA-256、路径/URI、角色、来源、版本、许可；FAISS 向量可重建；评测真值独立 sealed；LangGraph checkpoint 独立 SQLite；LangSmith、Open Notebook、Flint 不作为事实源。
- **理由**：同时获得关系约束与大文件能力；避免 filesystem-first 多源台账对不上；避免 BLOB 让库膨胀、备份/并发/Range 读取变差。
- **边界/代价**：单机 SQLite 假设；多用户/规模化时结构化迁 PostgreSQL、大文件迁对象存储；文件移动/删除需 `verify` 显式报错；数据库与文件系统靠 SHA 绑定，必须重算不能信任路径。
- **关联**：[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[data/README.md](../data/README.md)、[overall.md](architecture/overall.md)、[D-003 原件只引用](#d-003-原件只引用上传才复制)。

## D-012 最终技术栈

- **决策**：**Open Notebook 二开**（Next.js/React，只做 UI；保留 citation/trace/PDF 服务；新增自定义 ArtifactRenderer；不接其自带 RAG/向量库/数据库作事实源）+ **FastAPI**/Uvicorn/Pydantic/OpenAPI（Python 3.12，uv；保留 CLI）+ **LangGraph**（节点 `load_session → plan_query → route → literature/numeric/metadata → tool nodes → synthesize/evidence → validate_citations → persist → finalize`；`langgraph-checkpoint-sqlite` 独立库；`thread_id=session_id`；预算/allowlist/人工中断）+ **MinerU** + **LangSmith**（trace + 开发集 experiments）+ **Ragas** + 自定义 evaluator + 本地 sealed 评测 + **Flint** View Artifact。
- **理由**：成熟开源组件覆盖 UI、编排、观测、解析与图表，降低工程量；LangGraph 与 LangSmith 配套；FastAPI 统一收口 UI/CLI/API；DeepSeek 仅 planning/synthesis；非商业毕设可放心依赖/二开，保留归属与许可证声明。
- **边界/代价**：跨 Node/Python 技术栈集成；LangSmith 云端需遵守数据边界（只 trace/开发集，不放整篇 PDF/真值；若不能出域用自托管 Langfuse 备选，不同时上两套）；MinerU、bge-m3、reranker 的 CPU 延迟与 Windows 适配需实测。
- **关联**：[overall.md](architecture/overall.md)、[01 交互与工作台](architecture/functional/01-interaction-workspace.md)、[03 Runtime 与会话](architecture/functional/03-runtime-session.md)、[final-module-implementation.md](implementation/final-module-implementation.md)、[module-reuse-matrix.md](implementation/module-reuse-matrix.md)。

## D-013 图表渲染：microsoft/flint-chart

- **决策**：View Artifact 的 `chart` 用 **microsoft/flint-chart**（MIT）；作为 Open Notebook React 前端依赖 + 薄包装；`data` 必须由确定性工具产出，LLM 只写 `chart_spec`/注释；`provenance` 含 `tool/run_ids/params/data_hash/flint_version`；表格/表单/时间线/证据卡用 React/JSON Schema；as-of/筛选等改变权威数值的交互回调后端重算；`digitized_*` 单独类型 + 人工确认；导出 PNG/SVG/CSV/JSON + provenance；写入 `output_artifacts`。
- **理由**：Flint 的 chart spec 适合 agent 输出可编辑图表；MIT 允许二开；52 图、5 个渲染后端（Vega-Lite/ECharts/Chart.js/Plotly/Excel）、14 主题、23 交互；React `<FlintChart>` 与 PNG/SVG/native spec 导出；Python port 仅预览未发布，不影响主后端。
- **边界/代价**：Flint 对多序列 FE、Nyquist 散点、误差棒等科学图覆盖需 PoC；个别类型不支持时回退 ECharts/Vega-Lite 原生 spec，不整体换框架；后端不直接依赖 Flint。
- **关联**：[09 View Artifact](architecture/functional/09-view-artifacts.md)、[module-reuse-matrix](implementation/module-reuse-matrix.md)、[flint-chart](https://github.com/microsoft/flint-chart)。

## D-014 RAG 最终方案

- **决策**：采用最终混合 RAG：MinerU 结构 chunk（约 250–450 词，表格/图注独立，重叠约 40 词）→ metadata 过滤 → BM25 top 100 + bge-m3/FAISS top 100 → RRF（k=60，初始 0.5/0.5）→ bge-reranker-v2-m3 top 40 → 去重/每篇≤3/MMR（λ=0.7）/多篇题每篇≥1 → 父块/章节/页扩窗 + `evidence_span` → 6–8 条/约 4–6k tokens → `evidence` 模式或 DeepSeek claims（`evidence_id` 强绑定，无效丢弃/回退/abstain）→ 校验/持久化/回执 + LangSmith trace；复杂问题由 LangGraph 有界多跳/跨篇子图处理；表格/SI/数值路由 run store + View Artifact；LangSmith + Ragas 做开发集，最终测试在本地 sealed；30–50 条冻结问题。不做纯向量 RAG、黑盒 RAG 框架、LLM 选证据/算数、整篇 PDF 外发。
- **理由**：混合检索兼顾精确术语/数字与语义/跨语言；结构解析与 bbox/`evidence_span` 是可回查前提；RRF + rerank + MMR 在召回、精度、多样性间平衡；全部节点确定性、可记录，便于评测与复现；直接按最终方案实现，避免“先简后繁”的返工与口径漂移。
- **边界/代价**：模型与索引带来 CPU 延迟与维护成本，需记录版本/参数；初始融合权重与 rerank 参数只按开发集调整；LangSmith 仅观测/开发集，本地回执与证据链是权威。
- **关联**：[10 RAG 最终方案](architecture/functional/10-rag-pipeline.md)、[07 独立评测](architecture/functional/07-evaluation.md)、[module-reuse-matrix](implementation/module-reuse-matrix.md)、[acceptance.md](acceptance.md)。
