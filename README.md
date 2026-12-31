# CO2PR Notebook

> 面向 CO₂ 电还原稳定性研究的科研智能体：文献证据问答 + 运行/时序预测 + 可回查证据链

本仓库是项目唯一的开发、文档与验收仓库。文档描述**最终目标方案与实现契约**，作为整个开发过程的指导与验收依据。原始 PDF、导入台账与 Zotero 仅只读引用。

## 实施优先级（非进度）

- **首期（P0–P6）**：先完成 NotebookLM 类文献证据问答——文献/解析/证据、混合 RAG、Runtime/API、工作台、寻踪/verify、人工复核与文献评测。
- **后置（P7–P8）**：再完成时序预测与数值扩展——run/series、预测/比较/评分、View Artifact、数值评测与全系统最终验收。
- 最终架构与验收要求不裁剪；阶段范围、人工门与进度只在 [阶段验收](docs/phased-acceptance.md) 维护。

## 项目范围

1. **文献证据问答**：146 篇已核验正文（可扩展 SI/源表）→ MinerU 结构解析 → 混合 RAG → 带页码/原文引用的回答 → trace/verify。
2. **数值/时序**：运行/观测库 → 基线/零样本预测与条件比较 → View Artifact 交互图/表 → 显式评分与 sealed 评测。
3. **智能体编排**：Open Notebook 二开 UI → FastAPI → LangGraph Runtime → 确定性工具 → SQLite/FAISS/原件。
4. **观测与评测**：LangSmith（trace + 开发集 experiments）+ Ragas + 自定义 evaluator；最终测试本地 `evals/sealed`。

首期先交付第 1 项及第 3、4 项中的文献部分；第 2 项与第 4 项中的数值评测后置。

明确不做的内容与可选扩展见 [docs/roadmap.md](docs/roadmap.md) 与 [D-009](docs/decisions.md)。

## 最终技术栈

| 模块 | 选型 |
| --- | --- |
| 交互工作台 | **Open Notebook 二开**（Next.js/React 前端；保留我们的 citation/trace/PDF 服务；后端用我们的 FastAPI） |
| 后端/API | FastAPI + Uvicorn + Pydantic；OpenAPI；CLI 保留 |
| Agent Runtime | **LangGraph**（显式节点、状态、预算、人工中断、检查点）；`langgraph-checkpoint-sqlite` |
| 文献解析 | **MinerU**（版面/表格/公式/图注/OCR）主解析；Poppler 回退/基线 |
| RAG | FTS5/BM25 + **bge-m3**/FAISS dense（各 top 100）→ **RRF(k=60)** → **bge-reranker-v2-m3**（top 40）→ MMR/每篇≤3 → evidence_span；LangGraph 多跳/跨篇 |
| 数值/时序 | 运行/观测库 + persistence/early mean/trend 基线 + **Chronos 或 TimesFM/Moirai** 零样本基线（可选 1 个适配器） |
| 输出物 | **View Artifact**：模型/工具输出 JSON → 前端渲染；图表用 **microsoft/flint-chart**（MIT）；表格/表单/时间线/证据卡 |
| 观测/评测 | **LangSmith**（trace + dev experiments）+ **Ragas**；最终测试用本地 `evals/sealed` + 本地 runner |
| 存储 | SQLite 事实源 + FTS5 + FAISS 向量（可重建）+ 文件系统原件；LangGraph checkpoint 独立库；sealed truth 独立 |
| 模型 | DeepSeek：仅 query planning / evidence-grounded synthesis；不选证据、不算数值、不读真值 |

## 系统工作方式

完整目标流程如下；首期只交付其中的文献链，数值预测/比较/评分与 View Artifact 后置。

```text
Open Notebook（UI）
  → FastAPI 后端
  → LangGraph Runtime（load_session → plan_query → route → literature/numeric/metadata）
  → 文献：MinerU 解析 → parse_units/chunk → FTS5 BM25 + bge-m3/FAISS → RRF → rerank → MMR → evidence_span
  → 生成：evidence 摘录 或 DeepSeek claims JSON（evidence_id 强绑定/无效丢弃/回退 abstain）
  → 数值：run.query(as-of/delay) → forecast/compare → View Artifact（Flint）
  → 本地 sessions/claims/citations/receipts + LangSmith trace + verify/trace
  → 评测：LangSmith dev experiments + Ragas；最终测试本地 sealed
```

## 设计原则

1. **原件是事实源，解析/索引是可重建派生层**：PDF/SI/源表只读；解析/向量/索引可重建；引用回查原件 SHA。
2. **单一 Runtime**：UI、CLI 与自动化都经 FastAPI → LangGraph；功能经共用工具访问数据，不绕过证据链。
3. **确定性优先、模型受约束**：检索/融合/重排/数值/校验由确定性代码完成；LLM 只做 query planning 与给定证据的归纳，不选证据、不算数值、不读真值。
4. **证据/真值隔离**：文献证据、数值观测、评测真值分域；sealed truth 运行时不可读；测试集只评不调参。
5. **可回查/可复现**：claim → citation → evidence_span → parse → SHA → source；回执固定版本/参数/哈希；LangSmith trace 关联本地 receipt。
6. **混合存储**：结构化记录/索引/会话进 SQLite（+ FAISS 向量），大原件进文件系统。
7. **复用/二开**：外围用开源（Open Notebook、MinerU、LangGraph、LangSmith、Ragas、bge-m3、Flint）；证据链/评测隔离/数值防泄漏/领域规则自研。

## 文档导航

- 架构：
  - [架构文档索引](docs/architecture/README.md)（整体/功能/图）
  - [整体架构](docs/architecture/overall.md)
  - 功能架构：
    - [01 交互与工作台](docs/architecture/functional/01-interaction-workspace.md)
    - [02 文献证据](docs/architecture/functional/02-literature-evidence.md)
    - [03 Runtime 与会话](docs/architecture/functional/03-runtime-session.md)
    - [04 共用本地工具](docs/architecture/functional/04-shared-tools.md)
    - [05 数值分析](docs/architecture/functional/05-numeric-analysis.md)
    - [06 寻踪、回执与核验](docs/architecture/functional/06-provenance-receipts.md)
    - [07 独立评测](docs/architecture/functional/07-evaluation.md)
    - [08 数据与契约](docs/architecture/functional/08-data-and-contracts.md)
    - [09 View Artifact](docs/architecture/functional/09-view-artifacts.md)
    - [10 RAG / 检索问答（最终方案）](docs/architecture/functional/10-rag-pipeline.md)
- 实现与验收：
  - [最终模块实现表](docs/implementation/final-module-implementation.md)（S01–S13 / R01–R16）
  - [模块复用/二开总表](docs/implementation/module-reuse-matrix.md)（自研/复用/二开）
  - [验收与风险](docs/acceptance.md)
  - [阶段验收](docs/phased-acceptance.md)（P0–P8：首期 NotebookLM P0–P6，时序 P7–P8 后置；含人工门与进度 checkbox）
  - [API 契约与使用案例](docs/api-contract.md)（HTTP v1：鉴权、错误、每个接口的示例）
- 其他：[决策记录](docs/decisions.md)、[语料与 metadata](docs/sources.md)、[后续扩展与非目标](docs/roadmap.md)、[协作规则](AGENTS.md)

## 数据与事实源

- 原始 PDF/SI/源表：只读；Zotero 原件不复制不改；上传副本 `data/sources/<sha>.pdf`。
- 项目 SQLite `data/notebook.sqlite`：文献、解析、证据、会话、回执、运行观测、输出工件；FAISS 向量可重建。
- 评测真值/人工标注：独立 `evals/sealed`，运行时/检索/模型不可读。
- `data/`、`artifacts/`、`evals/dev`、`evals/sealed`、`evals/runs`、`.env` 不入 Git（`evals/runner/` 代码入库）；PDF 不随仓库分发。
- 事实源：原件（SHA-256）+ SQLite 事实记录；派生可重建：FTS5、FAISS、`pages`、`chunks`；非事实源：LangSmith、checkpoint、Open Notebook、Flint 渲染。

## 仓库结构（目标）

```text
CO2PR-Notebook/
├── co2pr_nb/                # 核心 Python 包：CLI、检索、证据链、Runtime 适配、解析/数值工具
├── co2pr_notebook_api/      # FastAPI 后端（LangGraph/LangSmith/MinerU adapter 等）
├── frontend/                # Open Notebook fork（Next.js/React）；ArtifactRenderer 后置 P7
├── evals/
│   ├── runner/              # 本地 sealed runner / evaluator 代码（入库）
│   ├── dev/ · sealed/       # 开发集 / 封存真值（Git 忽略）
│   └── runs/                # 本地运行报告/回执（Git 忽略）
├── tests/                   # 单元/契约/集成/端到端
├── docs/
│   ├── api-contract.md      # HTTP v1 API 契约与每个接口的使用案例
│   ├── architecture/        # 整体 + 功能架构 + diagrams
│   ├── implementation/      # 最终实现表、复用/二开总表
│   ├── decisions.md         # 决策
│   ├── acceptance.md        # 验收与风险
│   ├── phased-acceptance.md # 阶段实施、人工验收与进度 checkbox
│   ├── sources.md           # 语料/metadata
│   └── roadmap.md           # 后续扩展与非目标
├── scripts/                 # 语料重建与维护脚本
├── data/                    # SQLite、上传副本、FAISS/checkpoint（Git 忽略）
└── artifacts/               # 导入报告、日志、导出（Git 忽略）
```

## 开发约定

- 开发前先读 [AGENTS.md](AGENTS.md) 与对应功能文档；表/字段/接口/选型变更同步 `docs/architecture/*`、`docs/implementation/*`、`docs/decisions.md`，并更新 [API 契约](docs/api-contract.md)、[验收与风险](docs/acceptance.md) 与 [阶段验收](docs/phased-acceptance.md)。
- 架构图以 Next AI Draw.io 维护：可编辑源为 [docs/architecture/diagrams/co2pr-architecture.drawio](docs/architecture/diagrams/co2pr-architecture.drawio)，PNG 从该源文件按页导出，正文保留可编辑 Mermaid。改图后更新源文件并重新导出对应 PNG。
- 指导文档只描述最终方案、契约、开发约束与验收条件；阶段实施、人工验收与 checkbox 进度只在 [阶段验收](docs/phased-acceptance.md) 动态维护，其他文档不写进度状态；实现与文档不一致时先修文档再改代码。
- 不修改 Zotero、原件与 sealed；不把整篇 PDF/原始表/真值发给模型或 LangSmith。

## 环境与依赖

| 组件 | 要求 |
| --- | --- |
| Python | 3.12（uv 管理）；FastAPI/Uvicorn/Pydantic、LangGraph、LangSmith、SQLite、FAISS、Ragas |
| 前端 | Node/Next.js（Open Notebook fork）；Flint（`flint-chart` React） |
| 解析 | MinerU（独立 Python 3.12 环境/子进程）；Poppler（`pdfinfo` / `pdftotext`）作回退与校验 |
| 模型 | DeepSeek（`DEEPSEEK_API_KEY`；`CO2PR_LLM_MODEL` 可选）；bge-m3 / bge-reranker-v2-m3 权重；Chronos 或 TimesFM/Moirai 权重（预置） |
| 数据 | SQLite + FTS5；FAISS；文件系统原件；Zotero 只读 |

模型只接收问题与限定证据窗口；DeepSeek 只做 query planning 与证据归纳，失败/未配置时回退证据摘录并注明。
