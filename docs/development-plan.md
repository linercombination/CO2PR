# 开发计划：按选定技术栈与 RAG 方案重新整理

日期：2026-12-31  
状态：**开发基线 v0.2**（选型已定，代码尚未按此重构；现有 MVP 继续可用）  
说明：RAG 最终方案已改为不分阶段的终态设计，见 [10-rag-pipeline.md](architecture/functional/10-rag-pipeline.md) 与 D-014；本文中的 P0–P3 仅作开发排期参考，不代表方案分阶段。
关联：[整体架构](architecture/overall.md)、[RAG 功能架构 02](architecture/functional/02-literature-evidence.md)、[Runtime 03](architecture/functional/03-runtime-session.md)、[评测 07](architecture/functional/07-evaluation.md)、[数据 08](architecture/functional/08-data-and-contracts.md)

## 1. 已定技术栈

| 模块 | 选型 | 边界 |
| --- | --- | --- |
| 交互工作台 | **Open Notebook 二开**（Next.js/React + FastAPI） | 只做 UI/交互；保留我们的 citation/trace/PDF 服务；不把它的 RAG/向量库/数据库当事实源 |
| 文献解析 | **MinerU**（可选适配器；Poppler 仍作基线与回退） | 负责版面/表格/公式/图注/OCR；输出映射到我们的 parse_units，版本化 |
| Agent Runtime | **LangGraph** | 编排 Ask/Trend/Compare 等图；工具确定性；模型只在 synthesis/可选 query rewrite 节点 |
| 观测与评测 | **LangSmith**（开发集/追踪/实验）+ 本地封存真值 | 本地 `receipts`/evidence chain 仍是事实源；sealed test truth 不上传到运行时可见数据集 |
| 输出物 | **View Artifact**：模型/工具输出 JSON → 前端渲染交互图表/表单；图表用 **microsoft/flint-chart**（MIT；52 图/5 后端/23 交互，React 组件） | 数值必须由确定性工具产出；LLM 只写 Flint chart_spec/注释；artifact 带 provenance/哈希/flint_version；详见 [09-view-artifacts.md](architecture/functional/09-view-artifacts.md) |
| 存储 | SQLite 事实源 + 文件系统原件（混合存储） | 保持“数据库存结构化记录/索引，文件系统存 PDF/SI/原始文件” |
| RAG | 先 FTS5 + 结构感知 chunk；R1 再评估 dense + rerank | 不先上向量库；以评测决定是否混合检索 |

## 2. 当前基线（已完成，不要丢）

- 146 篇 Zotero 正文 PDF 已导入，metadata 进 `sources`；3,035 页、13,398 个检索块；SHA-256 146/146 与台账一致。
- SQLite 表：`sources/artifacts/parse_versions/pages/chunks/chunks_fts/sessions/claims/citations/retrieval_log/receipts`。
- 实测：FTS5 BM25 + 中英领域别名/缩写；证据摘录（离线）/可选 LLM 归纳；CLI/Web；trace/verify；7 个单元测试通过。
- 未实现：MinerU/parse_units/bbox/表格、SI/源表、run/observation、output_artifacts、LangGraph/LangSmith、Open Notebook UI、封存评测。

## 3. 目标模块开发清单

| 编号 | 模块 | 现有 | 要开发/改造 | 依赖 | 验收 | 阶段 |
| --- | --- | --- | --- | --- | --- | --- |
| M01 | 数据与契约 v2 | 文献表已实现 | 迁移：artifact 增加 kind/media_type/version/license/source_ref/zotero_attachment_key；新表 `artifact_source`、`parse_units`、`evidence_span`、`science_run/source/observation`、`output_artifacts`、`tool_calls`、`langsmith_run_id`（receipt/session）；迁移脚本 + 备份 | — | 现有 146 篇/会话/引用不丢；旧回执可读；schema_version=2；迁移测试 | P0 |
| M02 | 原件与 SI/源表导入 | 146 正文；Zotero 只读 | 通用 artifact 导入（role=main/si/source_data/figure）；导入本机 SI PDF/XLSX/CSV/TXT；去重 SHA；来源/版本/许可/回执；SI 可用 MinerU/Poppler 解析入索引 | M01 | SI 文件有记录、可追溯、可按 role 过滤；不覆盖/不改原件；重复 SHA 幂等 | P1 |
| M03 | MinerU 适配器 | Poppler 页文本 | `parser='mineru'`：章节/段落/表格/图注/公式/bbox；映射 parse_units；页/块/单元格锚点；版本/配置/覆盖率/OCR 标记；Poppler 回退；独立 Python 环境（建议 3.12） | M01 | 5–10 份 SI/表格样本对比 Poppler；表格/图注锚点可回查；解析失败可回退/重试 | P0–P1 |
| M04 | 结构感知切块与索引 | 900 字符段落块、FTS5 | 以 parse_units 生成 retrieval chunks（约 250–450 词，表格/图注独立、section_path）；evidence_span；metadata 过滤；保留 FTS5；加 bge-m3 embedding + FAISS（最终方案） | M01/M03 | 引用精确子串/页码/锚点可 verify；索引可重建；最终 RAG 评测基线 | P0–P1 |
| M05 | 检索/融合/重排/上下文 | FTS5 + 别名 + 确定性重排 | 最终采用 FTS5 BM25 + bge-m3/FAISS dense（各 top 100）→ RRF(k=60) → bge-reranker-v2-m3（top 40）→ MMR/每篇≤3/多篇覆盖 → 证据扩窗；保留数值/时长 proximity | M04 | 按最终 RAG 方案验收：Recall@k、引用支持、弃答、verify、延迟 | P1 |
| M06 | 生成/引用/核验 | 证据摘录 + 可选 DeepSeek；trace/verify | 统一 claims JSON schema；evidence_id 强绑定；多篇/比较输出；abstain；中文回答/英文引用；`evidence_span` 落库；verify 覆盖新锚点；LangSmith trace id 入回执 | M01/M05 | 无有效证据不生成 claim；verify 通过；伪造引用被丢弃；翻译/摘要可追溯 | P0–P1 |
| M07 | LangGraph Runtime | 薄 `qa.ask` | `load_session → route → literature/trend/compare → tool nodes → synthesize/evidence → validate → persist → finalize`；State/预算；`langgraph-checkpoint-sqlite`；thread_id=session_id；工具注册/allowlist；不读评测真值 | M01/M06 | 当前 `ask` 行为等价回归；图可 checkpoint/resume；LangSmith trace 完整；工具/预算可审计 | P0 |
| M08 | FastAPI 后端 | 标准库 HTTP server | 用 FastAPI 收口现有接口：`/api/ask`、`/api/session`、`/api/sources`、`/api/source`、`/api/trace`、`/api/verify`、`/pdf/<sha>`、`/api/upload`；新增 `/api/artifacts`、`/api/review`、`/api/health`；OpenAPI；错误语义保持一致 | M07 | CLI/现有 UI 兼容；Open Notebook 能调用；并发/错误处理；接口契约测试 | P0 |
| M09 | Open Notebook UI 二开 | 自研单页 | fork Open Notebook 前端；API client 指向我们的 FastAPI；保留/实现 citation 卡片、页码、打开原文、trace/verify；加入 View Artifact 渲染面板；映射 notebook/source/chat；隐藏/替换其 RAG 设置 | M08/M11 | 来源列表→提问→引用→原文跳页→核验闭环；不出现两套 RAG/两个事实源；UI 验收 | P1 |
| M10 | LangSmith + 本地封存评测 | 7 单测 + 手工抽查 | LangSmith project/env；LangGraph/工具 trace；dev dataset + experiment；自定义 evaluator（citation support/abstain/scope）；Ragas（faithfulness/context）；本地 `evals/sealed` + runner；指标导出 | M06/M07 | 30–50 条冻结问题；dev 可复跑；sealed test 只读本地；报告含分母/失败清单；无泄漏 | P1–P2 |
| M11 | View Artifact | 无图表/导出 | `output_artifacts` 表 + JSON schema（chart/table/form/timeline/evidence/digitized_*）；后端生成/校验/哈希；前端 **Flint（`<FlintChart>`）** 渲染 chart + 表格/JSON Schema 表单/时间线/证据卡；Flint 语义事件 + 后端重算；导出 PNG/SVG/CSV/JSON；人工确认写 review | M01/M08/M09 | 首个小 demo：`forecast.trend` JSON → Flint 交互图（as-of 滑块回调后端）；表单可提交人工核验；artifact 可追溯数据/参数/flint_version | P1–P2 |
| M12 | 数值/时序 | 未实现；本机 Weseler TXT 可用 | `run.ingest/read/query`；persistence/early mean/trend 基线；Chronos/TimesFM/Moirai 中选 1 个零样本基线；必要时 AdaPTS/TFMAdapter 选 1 个；as-of/delay/预测/评分分离；输出 View Artifact；LangSmith 评测 | M01/M07/M11 | 导入 Weseler/PiperION；基线+基础模型对照；无未来泄漏；图表/回执可追溯；不拿电池/RUL 结果当 CO2RR 结论 | P2 |
| M13 | 领域规则与标注 | 别名表、低文本标记 | 扩充 CO2RR 术语/单位/中文别名；数值/时长约束解析；OCR/低文本页可信度；人工复核表单与标注规范；评测集问题/真值/证据标注 | M05/M10/M11 | 标注可追溯；歧义/未知记 UNKNOWN；人工复核状态可查 | P1–P2 |
| M14 | 文档/测试/交付 | README/架构/决策/测试 | 架构文档 v2 同步（LangGraph/LangSmith/MinerU/Open Notebook/Artifacts/RAG）；端到端测试；演示脚本；论文/答辩材料（模块-方法-评测对应） | 全部 | 文档与实现一致；测试通过；可复现演示 | 持续 |

## 4. 阶段顺序（建议）

### P0：核心接入（先保持行为等价）
1. M01 数据迁移 v2 + 备份/回滚校验。
2. M08 FastAPI 收口现有接口（保持 `/api/*` 与 CLI 行为）。
3. M07 LangGraph 封装文献 `ask`（先单子图）；接入 LangSmith tracing；回执写 `langsmith_run_id`。
4. M06 evidence_span/claims/引用校验回归；保留当前证据摘录与 DeepSeek 回退。
5. 并行做 M09 Open Notebook 集成 spike（只读来源+ask+引用+PDF）。
6. 冻结 30 条 dev 问题（M10/M13）；建立 baseline 结果。

**P0 验收**：现有 146 篇、FTS5、trace/verify、7 单测通过；FastAPI 与 LangGraph 的 `ask` 输出与旧 `qa.ask` 可比；LangSmith 有完整 trace；无回归。

### P1：解析/RAG/UI 可用
1. M03 MinerU 适配 + M04 结构 chunk/parse_units/evidence_span；先 5–10 份 SI/表格样本。
2. M05 R1：embedding + RRF + rerank；与 R0 在 dev 集对比；延迟可接受才保留。
3. M09 Open Notebook UI：来源、提问、引用、原文、trace/verify、上传/导入。
4. M11 View Artifact 首版：chart/table + 一个交互表单；M10 LangSmith dev 实验 + 本地封存骨架。
5. M02 SI/源表导入（先本机可得文件；role/版本/许可/回执）。

**P1 验收**：dev 集指标（Recall/引用支持/弃答/verify）相对 baseline 有记录；UI 全链路；MinerU 结构可回查；无测试泄漏。

### P2：数值/图表/正式评测
1. M12 run store + Weseler/PiperION 入库；baselines；1 个基础模型（Chronos 或 TimesFM/Moirai）；结果 JSON→View Artifact（as-of 滑块/对比图）。
2. LangGraph 多跳/跨篇子图；表格/图注/SI 检索；numeric 路由（不交给 LLM 算数）。
3. M10 正式 dev/ sealed 评测；LangSmith 报告；人工复核；模型对照（evidence vs LLM；基线 vs 基础模型）。
4. 视时间做 M11 数字化 artifact（表格/曲线 + 人工确认）。

**P2 验收**：数值模块有 as-of/delay/回执/封存评价；RAG/Agent 对照有报告；无未来数据泄漏。

### P3：扩展（时间允许再做）
- 多笔记本/协作（Open Notebook 能力）、可选多 Agent/子图、RUL/失稳风险、WebPlotDigitizer 类曲线数字化、向量混合进一步调优、更多 SI/源数据。

## 5. RAG 最终方案（不分阶段）

最终方案见 [10-rag-pipeline.md](architecture/functional/10-rag-pipeline.md) 与 [D-014](decisions.md)：

- MinerU 结构解析/chunk（约 250–450 词；表格/图注独立）→ SQLite FTS5 BM25 + bge-m3/FAISS dense（各 top 100）→ RRF(k=60) → bge-reranker-v2-m3（top 40）→ MMR/每篇≤3/多篇覆盖 → 父块/章节扩窗 + evidence_span → 6–8 条证据/4–6k tokens。
- 查询理解：LangGraph `plan_query`（规则+LLM：语言/意图/数值约束/查询改写/子查询）；LLM 只用于召回规划和最终归纳。
- 生成：evidence 模式或 DeepSeek claims JSON（evidence_ids 强绑定、无效丢弃、回退/abstain）；数值/时长计算路由 run store/工具 + View Artifact。
- 评测：30–50 条冻结问题；LangSmith dev experiments + Ragas + 自定义 citation/abstain 指标；最终测试本地 `evals/sealed`。

不再使用 R0/R1/R2 分阶段表述；此前阶段仅作开发排期参考。

## 6. 接口与数据契约（初版）

- 保留：`POST /api/ask {question, scope, mode}` → `{session_id, status, mode, answer, claims, citations, artifacts?, retrieval, note, langsmith_run_id?}`；`GET /api/session/<id>`、`/api/trace/<id>`、`/api/verify/<id>`、`/api/sources`、`/api/source/<id>`、`/pdf/<sha>`、`POST /api/upload`。
- 新增：`GET/POST /api/artifacts`（读取/保存 View Artifact）、`POST /api/review`（人工确认/纠错）、`GET /api/health`。
- 工具 envelope：`{tool, arguments, session_id?, scope?, budget?}` → `{status, data, error, receipt_id}`；工具不调用 LLM、不读评测真值。
- View Artifact：`artifact_id/type/schema_version/title/data/spec/provenance/interactive`；`data` 来自确定性工具；`provenance` 含 run_ids/params/data_hash/tool/model/langsmith_run_id；写 `output_artifacts` 表并可在 UI 渲染/导出。

## 7. 依赖与运行环境

- 后端：Python 3.12（uv 管理）；FastAPI/Uvicorn、Pydantic、LangGraph、langgraph-checkpoint-sqlite、LangSmith、SQLite（WAL）。
- MinerU：独立环境（建议 Python 3.12）或子进程/服务；Poppler 保留；CPU 先验，必要时 GPU。
- 前端：Open Notebook fork（Node/Next.js）；只做 UI；API 指向我们的后端；自定义 citation/PDF/trace/artifact 组件。
- 观测：LangSmith 云端（毕设非商业；只发必要片段）；如需本地/离线，Langfuse 作为备选，不同时上两套。
- 关键边界：原始 PDF 只读、不整篇发给模型/LangSmith；`data/`、`artifacts/`、`evals/` 不入 Git；sealed truth 运行时不可读。

## 8. 测试与验收（贯穿）

- 保留现有 7 个单测；新增：schema 迁移/回滚、MinerU 映射、parse_units/evidence_span、scope/过滤、RRF/rerank、LangGraph 节点、FastAPI 契约、artifact schema、LangSmith trace id、sealed eval 隔离、篡改检测。
- 每次 RAG 改动在同一 dev 集回归；sealed test 只在版本冻结后跑一次。
- 真实语料验证单独记录：146 篇；SI 样本；Weseler 运行；不要用测试集调参。

## 9. 待确认/风险

1. Open Notebook 是只 fork 前端还是也把后端 FastAPI 合并？建议先只 fork 前端，边界清晰；需要 spike 确认改造量。
2. LangSmith 云端 vs 自托管：毕设建议云端；如数据不能出域，换 Langfuse 自托管。
3. Embedding/reranker 具体模型：先 R0 评测，再在 bge-m3 vs multilingual-e5-base 中选；CPU 延迟实测。
4. Artifact 图表渲染：**已定 microsoft/flint-chart**（MIT；见 D-013 与 09-view-artifacts.md）；下一步做 Flint × Open Notebook React 的 PoC，验证多序列 FE/Nyquist/误差棒/导出。
5. MinerU 首批范围：先 SI/表格密集论文，不立即替换全量 146 篇。
