# 决策记录

格式：编号 · 日期 · 状态 · 背景 → 决策 → 影响/代价。当前均为 2026-12-31 的 MVP 决策。

## D-001 干净重启，旧仓库归档
- **背景**：旧仓库积累了大量研究文档、筛选台账、多个分支与两套 MVP 实验；用户反馈文献整理乱、很多 metadata 没整理，希望重新整理项目文档、保留原始文献、从新开始构建项目。
- **决策**：新建 `E:\CO2PR-Notebook`，只保留一套清晰文档与 MVP 代码；旧仓库 `E:\CO2PR`（`145b811`）保留为归档，不删除、不迁移旧代码；原始 PDF 与 Zotero 原样保留。
- **代价**：两套仓库短期并存；旧仓库的采集工具/686 台账以只读方式被引用。

## D-002 语料选定：Zotero 已核验的 146 篇
- **背景**：Zotero 中已有 146 条 `CO2PR` 保留文献（正文 PDF 594.6 MB，SHA 全部与项目台账一致），metadata 由 Zotero 维护；686 条筛选台账里其余文献尚未全部取得可读 PDF。
- **决策**：MVP 先导入 146 篇已核验正文；metadata 读 Zotero 只读库（`immutable=1`）+ `screening-review.csv`；`results.jsonl` 的 `pdf_sha256` 用作导入校验。DOI 缺失的 21 篇保留空值，不猜。
- **代价**：语料以已取得正文的文献为主，存在获取偏差；excluded/pending 暂不在库中；后续按需补 SI/源表。

## D-003 原件只引用、不复制；上传才复制
- **决策**：Zotero 导入的 PDF 只记录绝对路径 + SHA-256，读时/核验时复核；上传 PDF 复制到 `data/sources/<sha>.pdf`，同样按 SHA 定位；SQLite 不存 BLOB。
- **代价**：Zotero 文件移动/删除会导致来源不可用，但 `verify` 会明确报 `source_file_missing`；比复制 594 MB 更干净，也避免与 Zotero 双份原件。

## D-004 解析：Poppler 读取顺序 + 页/块级切块；暂不上 MinerU/OCR
- **背景**：本机无独立 GPU；146 篇以英文电子版论文为主，文字层可用。
- **决策**：用 Poppler `pdftotext -enc UTF-8`（读取顺序，不用 `-layout`）抽纯文本，清理连字/断行连字符；按段落约 900 字符切块，跳过参考文献；记录 `parse_version`、页覆盖率、低文本页；暂不接 MinerU/OCR/表格单元。
- **代价**：没有 bbox/表格单元/图注锚点；双栏或复杂 PDF 的阅读顺序可能不完美；扫描页标记为低文本；这些留给后续路线。

## D-005 存储：单 SQLite + FTS5，不引入向量库
- **决策**：一个 `data/notebook.sqlite` 保存 sources/artifacts/parse_versions/pages/chunks/sessions/claims/citations/retrieval_log/receipts；FTS5 外部内容表 + porter tokenizer。
- **代价**：无语义召回；中文问题依赖领域别名表；后续若评测发现召回缺口，再在 FTS5 上叠加向量混合。

## D-006 检索：显式范围 + 双语别名 + 确定性重排
- **决策**：范围 all/core/topic/method/background/source:id；查询扩展中英术语与缩写；BM25 候选后按术语覆盖/标题命中重排、去重、每篇上限 3；每篇/范围写入回执；零命中严格 abstain。
- **代价**：中文提问依赖领域词表，非领域词可能识别不到；不擅自用 LLM 改写查询（避免不可复现）；可后续加“模型查询改写”但须记录并允许关闭。

## D-007 答案：离线证据摘录为默认；LLM 只做可选归纳
- **背景**：当前环境未配置 `DEEPSEEK_API_KEY`，且用户要求答案可追溯。
- **决策**：默认 `evidence` 模式直接返回最相关原文片段 + 页码 + 引用；配置 Key 后可 `llm` 模式，模型只收到问题和证据窗口，输出 JSON claims + evidence_ids；校验失败/网络失败/Key 缺失自动回退并在 note 说明。
- **代价**：离线模式回答是英文摘录、不是中文综述；LLM 模式质量依赖模型且会产生调用费用；二者都不等于人工核验。

## D-008 寻踪与核验：引用必须能重算回原件
- **决策**：持久化 sessions/claims/citations/receipts；citation 存精确 quote、页、chunk_uid、sha、source；`trace` 输出完整链；`verify` 重算原件 SHA-256、重读存储页文本与当前 Poppler 重抽取页、核对 quote。
- **代价**：`verify` 需读原件，批量核验会慢；OCR/低文本页只给 warning，不代表语义正确；人工复核状态尚未接入 UI（预留 verification 字段）。

## D-009 暂不做的事
- 不做数值趋势/预测/条件比较工具、封存真值评测、多笔记本/账户、Zotero 写回、表格数字化、全量 OCR、向量库。
- **原因**：先把“文献 → 解析 → 检索 → 带出处回答 → 回查”闭环跑通并验证；这些能力在旧仓库有研究基础，待新闭环稳定后按路线接入。

## D-010 架构文档拆分为“整体架构 + 功能架构”
- **背景**：原先的 `docs/architecture.md` 只覆盖文献解析、存储、召回与问答，是单个功能的架构，不覆盖整个 Agent 的入口、Runtime/会话、数值分析、共用工具、寻踪、评测与数据边界；用户指出应归类为功能架构，并补充整体架构与各功能架构。
- **决策**：将原文档迁移为 `docs/architecture/functional/02-literature-evidence.md`；新增 `docs/architecture/overall.md`（整体 Agent 架构）、`docs/architecture/README.md`（索引/状态图例/A–L 对照）、其余功能架构 01/03/04/05/06/07/08；同时生成整体、功能总览、Runtime、数值、评测五张图，旧图归位为 `diagrams/literature-evidence.png`。明确区分 ✅ 已实现 / 🟡 部分·雏形 / ⬜ 规划。
- **关键变化**：新增目标 Runtime 形态（Session Manager / Router / Executor / Tool Dispatcher / Model Gateway / Context-Memory）、工具契约与目录、数值运行/观测与防泄漏、评测隔离与封存真值、统一数据契约。当前代码**没有**因此改变：文献问答仍是唯一完整实现的路径，Runtime 为薄实现，数值/评测/通用工具调度仍为规划。
- **影响/代价**：文档增多（1 篇整体 + 8 篇功能 + 索引 + 6 张图）；后续改架构需同步 `overall`/对应功能文档/`decisions` 并重画图；未实现能力明确标注，避免把规划误读为已落地。
- **关联**：`docs/architecture/README.md`、`docs/architecture/overall.md`、`docs/architecture/functional/*.md`、`scripts/draw_architectures.py`、`scripts/draw_architecture.py`。

## D-011 存储选型：数据库 + 文件系统混合，而非全文件或全 BLOB
- **背景**：用户询问“现在用文件系统存储，是不是应该用数据库实现”。需要澄清旧仓库 PaperStore（filesystem-first：record.json/metadata 快照/PDF/报告）与新项目的差别，并固定后续选型。
- **决策**：结构化记录（metadata、筛选、解析版本、证据、会话、回执、运行观测、评测索引）用 SQLite（单机 MVP；规模化迁 PostgreSQL）；原始大文件（PDF、SI、原始表、图表/模型产物）放文件系统/对象存储，数据库只存 SHA-256、路径/URI、角色、来源、许可与版本。当前新项目已经如此：`data/notebook.sqlite` + 原件路径引用，不存 BLOB。
- **理由**：数据库给事务/外键/查询/去重/版本/一致性；文件系统给大文件、Range 读取、备份/迁移、内容寻址与权限边界。全文件会重现旧仓库多源台账对不上的问题；全 BLOB 会让库膨胀、备份/并发/流式读取变差。
- **边界**：小文件/单文件便携可例外存 BLOB，但不作为默认；评测真值仍放独立受保护库/目录；运行时/检索/模型不可读。
- **关联**：`docs/architecture/functional/08-data-and-contracts.md` §1.1、`docs/architecture/overall.md` L5。

## D-012 选定技术栈与开发计划（v0.2，待实现）
- **背景**：毕业设计为非商业研究，开源许可不是主要约束；用户决定用成熟开源组件加速，并明确：交互工作台二开 Open Notebook 并保留我们的 citation/trace/PDF 服务；文献解析用 MinerU；Agent Runtime 用 LangGraph 编排；观测/评测直接用与 LangGraph 配套的 LangSmith；图表/导出/表格图数字化做成模型/工具输出 JSON、前端渲染交互的 View Artifact。
- **决策**：采用上述技术栈；RAG 分阶段：R0 保留 FTS5 + MinerU 结构 chunk + 过滤/数值约束/evidence_span + 30–50 条 dev 集；R1 再按评测引入 embedding + RRF + rerank；R2 LangGraph 多跳/跨篇、表格/SI、numeric 路由与 View Artifact；R3 LangSmith 实验/Ragas + 本地封存测试。LangSmith 只做追踪/开发集评测，本地 `receipts`/evidence chain 与 sealed truth 仍是事实源；Open Notebook 只做 UI 不接管 RAG/事实源。
- **当前状态**：仅选型与计划；现有代码未按此重构。详细模块、依赖、验收与阶段见 [development-plan.md](development-plan.md)；架构文档随 P0/P1 实现同步更新。
- **代价/风险**：新增 FastAPI/LangGraph/LangSmith/MinerU/Open Notebook 集成复杂度；Open Notebook 前端耦合、LangSmith 云端数据边界、MinerU CPU/Windows 环境、embedding/rerank 延迟需 PoC；不把规划写成已实现。
- **关联**：`docs/development-plan.md`、`docs/architecture/overall.md`、`docs/architecture/functional/03-runtime-session.md`、`05-numeric-analysis.md`、`07-evaluation.md`、`08-data-and-contracts.md`。

## D-013 图表渲染选定 microsoft/flint-chart（MIT）
- **背景**：用户提出用 `microsoft/flint-chart` 做 View Artifact 的图表展示/二开。核对其仓库：MIT、v1.1（2026-11 更新）、52 种图、5 个渲染后端（Vega-Lite/ECharts/Chart.js/Plotly/Excel）、14 个主题、23 个交互预设、React `<FlintChart>`/`mountChart`、PNG/SVG/原生 spec 导出、MCP server；Python port 仅预览源码未发布。核心用途正是让 AI agent 用简短、可编辑的图表 spec 生成图表。
- **决策**：View Artifact 的 `chart` 类型使用 Flint 作为渲染/编译层，作为 Open Notebook React 前端的直接依赖 + 薄包装，先不 fork；MIT 允许后续按需二开模板/主题/后端。`data` 必须来自确定性工具，LLM 只可生成/修改 `chart_spec`/注释并需校验；`provenance` 记录工具/run/参数/data_hash/flint_version；其他 artifact 类型（table/form/timeline/evidence/digitized_*）用各自组件。
- **边界/风险**：Flint 的 Python port 未发布，后端 Python 不直接依赖；由前端/Node helper/MCP 编译或后端只存 spec，前端 Flint 渲染；先 PoC 多序列 FE、Nyquist 散点、误差棒/对比图，若个别科学图不支持则对该类型回退 ECharts/Vega-Lite，不整体换框架；语义交互（hover/brush）用 Flint，会改变权威数值的 as-of/筛选交互必须回调后端重算。
- **关联**：`docs/architecture/functional/09-view-artifacts.md`、`docs/development-plan.md` M11、[flint-chart](https://github.com/microsoft/flint-chart)。

## D-014 RAG 最终方案（不分阶段）
- **背景**：用户明确“我们是 agent 开发，不需要分阶段，只需要最终最优方案”。此前 R0–R3 的分阶段表述改为最终目标架构。
- **决策**：采用混合检索最终方案：MinerU 结构解析/chunk（约 250–450 词，表格/图注独立）→ SQLite FTS5 BM25 + bge-m3/FAISS dense（各 top 100）→ RRF(k=60) → bge-reranker-v2-m3（top 40）→ MMR/每篇≤3/多篇覆盖 → 父块/章节扩窗与 evidence_span → 6–8 条证据/4–6k tokens → evidence 模式或 DeepSeek claims JSON（evidence_id 强绑定/无效丢弃/回退 abstain）→ 本地 trace/verify/回执 + LangSmith trace；复杂问题由 LangGraph 有界多跳/跨篇子图；数值/时长计算路由 run store/工具 + View Artifact；LangSmith + Ragas 做 dev 评测，最终测试本地 sealed。
- **不做**：纯向量 RAG、黑盒 RAG 框架作核心、LLM 选证据/算数值、把整篇 PDF 给模型；不分 R0/R1/R2 阶段。
- **关联**：`docs/architecture/functional/10-rag-pipeline.md`（最终方案）、`docs/module-reuse-matrix.md`、`docs/development-plan.md`。





