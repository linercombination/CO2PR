# CO2PR Notebook

> 面向 CO₂ 电还原稳定性研究的科研智能体：文献证据问答 + 运行/时序预测 + 可回查证据链

这是 CO2PR 项目的干净重启版：旧仓库 `E:\CO2PR` 仅作归档保留（原始文献、Zotero、旧代码/台账不删除）；本项目使用一套清晰的最终架构与文档，从文献证据闭环扩展到完整科研智能体。

## 当前状态

- **当前代码 v0.1**：146 篇 Zotero 已核验正文已导入；SQLite + FTS5；证据摘录问答（离线）/可选 DeepSeek；claims/citations/回执；trace/verify；CLI + 临时单页 Web；7 个单元测试通过。
- **最终目标架构**（本仓库文档描述的完整方案，代码尚未切换）：Open Notebook 二开 UI → FastAPI 后端 → LangGraph Runtime →  MinerU 解析 + 混合 RAG + 数值/时序 + View Artifact → SQLite/FAISS/文件系统 → LangSmith/Ragas 观测评测 + 本地 sealed 真值。
- 当前实现与最终目标的逐项差距见 [docs/status.md](docs/status.md)；最终模块实现见 [docs/implementation/final-module-implementation.md](docs/implementation/final-module-implementation.md)。

## 最终技术栈（目标架构）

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

## 快速开始（当前 v0.1 代码）

Python 3.11+；PDF 解析需要 Poppler 的 `pdfinfo` / `pdftotext`。当前代码不需要新依赖即可运行；最终栈（FastAPI/LangGraph/MinerU/Flint 等）在实现后替换。

```powershell
cd E:\CO2PR-Notebook
# 状态/语料
python -m co2pr_nb status --db data\notebook.sqlite
# 命令行提问（当前为证据摘录；配置 DEEPSEEK_API_KEY 可切 AI 归纳）
python -m co2pr_nb ask --db data\notebook.sqlite "MEA 制 CO 的稳定性受哪些因素影响？"
# 临时单页 Web（最终会换成 Open Notebook 二开 UI）
python -m co2pr_nb serve --db data\notebook.sqlite --port 8765
# 测试
python -m unittest discover -s tests -v
```

## 最终系统怎么工作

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

## 文档导航

- 架构：
  - [架构文档索引](docs/architecture/README.md)（整体/功能/状态/图）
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
- 实现：
  - [最终模块实现表](docs/implementation/final-module-implementation.md)（S01–S13 / R01–R16）
  - [模块复用/二开总表](docs/implementation/module-reuse-matrix.md)（自研/复用/二开）
  - [当前实现状态与差距](docs/status.md)
- 其他：[决策记录](docs/decisions.md)、[语料与 metadata](docs/sources.md)、[旧仓库归档](docs/archive.md)、[后续扩展](docs/roadmap.md)、[协作规则](AGENTS.md)

## 数据与事实源

- 原始 PDF/SI/源表：只读；Zotero 原件不复制不改；上传副本 `data/sources/<sha>.pdf`。
- 项目 SQLite `data/notebook.sqlite`：文献、解析、证据、会话、回执、运行观测、输出工件；FAISS 向量可重建。
- 评测真值/人工标注：独立 `evals/sealed`，运行时/检索/模型不可读。
- `data/`、`artifacts/`、`evals/dev`、`evals/sealed`、`evals/runs`、`.env` 不入 Git（`evals/runner/` 代码入库）；PDF 不随仓库分发。

## 仓库结构（当前 + 目标）

```text
CO2PR-Notebook/
├── co2pr_nb/                # 当前 Python 包（v0.1；后续扩展 FastAPI/LangGraph/RAG/解析/数值）
├── co2pr_notebook_api/      # 目标：FastAPI 后端（deps: LangGraph/LangSmith/MinerU adapter 等）
├── frontend/                # 目标：Open Notebook fork（Next.js/React）
├── tests/                   # 单元/契约/集成/端到端
├── docs/
│   ├── architecture/        # 整体 + 功能架构 + diagrams
│   ├── implementation/      # 最终实现表、复用/二开总表
│   ├── status.md            # 当前状态/差距
│   ├── decisions.md         # 决策
│   ├── sources.md           # 语料/metadata
│   ├── archive.md           # 旧仓库归档
│   └── roadmap.md           # 后续扩展/非目标
├── scripts/                 # 重建语料、生成架构图
├── data/                    # SQLite、上传副本、FAISS/checkpoint（Git 忽略）
├── artifacts/               # 导入报告、日志、导出（Git 忽略）
└── evals/
    ├── runner/              # 本地 sealed runner / evaluator 代码（入库）
    ├── dev/ · sealed/       # 开发集 / 封存真值（Git 忽略）
    └── runs/                # 本地运行报告/回执（Git 忽略）
```

## 可选：DeepSeek 归纳

```powershell
$env:DEEPSEEK_API_KEY = '...'
$env:CO2PR_LLM_MODEL = 'deepseek-chat'   # 可选
```

只发送问题与检索到的有限证据窗口；模型只做 query planning/证据归纳；失败/未配置 Key 回退证据摘录并注明。
