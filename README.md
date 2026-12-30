# CO2PR Notebook

> 本地文献证据问答（类 NotebookLM）· 以 Zotero 中已核验的 CO₂ 电还原文献为语料

这是 CO2PR 项目的**干净重启版**：不删除旧仓库 `E:\CO2PR`（已归档，保留全部代码、文档与原始文献）；本仓库只保留一套最小、可工作的文档与代码，先把“文献导入 → 解析建库 → 提问 → 带页码/原文引用的回答 → 回查出处”这条闭环跑通。

当前状态：**MVP 已可运行**。语料为 Zotero 中已整理的 146 篇 CO₂RR 文献（正文 PDF，SHA-256 全部与项目台账核对一致）；默认**离线证据摘录模式**，不调用任何外部模型；配置 `DEEPSEEK_API_KEY` 后可切换为 AI 归纳，但仍只允许引用检索到的证据。

![CO2PR Agent 整体架构](docs/architecture/diagrams/overall.png)

> 上图是**整体架构**（入口 → 单一 Runtime/会话 → 功能服务 → 共用本地工具 → 数据/存储 → 结果/回执/出处 → 独立评测）。文献解析/问答只是其中一个功能，见 [功能架构 02](docs/architecture/functional/02-literature-evidence.md)。当前已实现范围用绿色/“已实现”标注，规划能力用灰色/“规划”标注。

## 快速开始

在 `E:\CO2PR-Notebook` 下执行（Python 3.11+；PDF 解析需要 Poppler 的 `pdfinfo` / `pdftotext`，本机已在 PATH 中）：

```powershell
# 1. 查看语料库状态
python -m co2pr_nb status --db data\notebook.sqlite

# 2. 命令行提问（默认证据摘录，答案带页码与原文）
python -m co2pr_nb ask --db data\notebook.sqlite "MEA 制 CO 的稳定性受哪些因素影响？"

# 3. 启动本地 Web 工作台
python -m co2pr_nb serve --db data\notebook.sqlite --port 8765
# 打开 http://127.0.0.1:8765

# 4. 运行测试
python -m unittest discover -s tests -v
```

Web 工作台提供：文献库浏览与筛选、单篇详情、范围选择（全部 / 核心 / 专题 / 方法 / 背景 / 单篇）、提问、带编号的引用卡片、点击打开原文 PDF 对应页、查看出处链、核验引用（重算 SHA-256 + 重读原文页）、上传本地 PDF。

## 界面预览

![工作台](docs/screenshot.png)

## 它现在能做什么

- **导入**：从 Zotero 只读读取 metadata（标题、作者、年份、期刊、DOI、摘要、标签），叠加项目筛选台账（decision、reason、reading_scope），逐篇核对 PDF 的 SHA-256；原始 PDF 留在 Zotero 存储位置，不复制、不修改。
- **解析**：Poppler 读取顺序抽取页文本，清理连字/断行连字符；按段落切块（约 900 字符，上限 1200）并跳过参考文献列表；记录解析器版本、页覆盖率、低文本页与告警。
- **存储**：一个 SQLite 文件 `data/notebook.sqlite` 保存 sources / artifacts / parse_versions / pages / chunks / sessions / claims / citations / receipts；FTS5 全文索引。
- **检索**：显式范围 + 英文/中文领域别名扩展 + FTS5 BM25 + 确定性重排（术语覆盖、标题命中、去重、每篇上限）。
- **回答**：默认“证据摘录”（不调用模型，直接给出最相关原文片段 + 页码 + 出处）；可选 DeepSeek 归纳，返回的每条 claim 必须绑定给定 evidence_id，否则被丢弃或回退为证据摘录。
- **寻踪**：claim → citation → chunk → parse_version → 原件 SHA-256 → 来源/Zotero 键；`trace` 查看、`verify` 重算哈希并重读原文页核对引用片段。
- **限制**：暂无向量检索、表格/图表级锚点、OCR、数值趋势/比较工具、封存真值评测；这些属于后续路线，见 [docs/roadmap.md](docs/roadmap.md)。

## 语料与数据边界

- 语料：146 篇 Zotero 已整理文献（正文 PDF，594.6 MB），来自 Zotero 文库中 `CO2PR` 标签的保留条目；对应 `E:\CO2PR\docs\CO2PR-686-PDF-first` 的 `zotero-mapping.csv`、`screening-review.csv`、`results.jsonl`（含每篇校验用 `pdf_sha256`）。
- 元数据来源：Zotero 只读库（`immutable=1` 只读连接，不写 Zotero SQLite）+ 项目筛选台账；缺失字段保留为空/UNKNOWN，不猜测。当前 DOI 125/146，摘要 144/146，标题/作者/年份/期刊 146/146。
- 原始 PDF 不提交到 Git；`data/` 与 `artifacts/` 已在 `.gitignore` 中排除。Zotero 里的原件不被修改或删除。
- 详细清单与统计见 [docs/sources.md](docs/sources.md)。

## 可选：接入 DeepSeek 归纳

在启动服务的 shell 中设置环境变量（不要写进仓库）：

```powershell
$env:DEEPSEEK_API_KEY = '...'
$env:CO2PR_LLM_MODEL = 'deepseek-chat'   # 可选，默认 deepseek-chat
python -m co2pr_nb serve --db data\notebook.sqlite --port 8765
```

只发送问题与检索到的少量证据窗口（不发送整篇 PDF）；模型输出经过 JSON 与 evidence_id 校验；调用失败、网络错误或未配置 Key 时自动回退为证据摘录，并在回答里注明。

## 文档

- [AGENTS.md](AGENTS.md)：项目协作与证据规则
- [docs/architecture/README.md](docs/architecture/README.md)：架构文档索引（整体 vs 功能、A–L 对照、状态图例）
- [docs/final-module-implementation.md](docs/final-module-implementation.md)：最终模块实现表（系统 S01–S13 + RAG R01–R16）
- [docs/module-reuse-matrix.md](docs/module-reuse-matrix.md)：各模块“自研 / 复用 / 二开”总表（含语料内工作与外部候选）
- [docs/development-plan.md](docs/development-plan.md)：按选定技术栈（Open Notebook 二开、MinerU、LangGraph、LangSmith、View Artifact）整理的模块开发计划
- [docs/architecture/overall.md](docs/architecture/overall.md)：**整体架构**（Agent 分层、Runtime、功能、工具、数据、评测与质量属性）
- 功能架构：
  - [01 交互与工作台](docs/architecture/functional/01-interaction-workspace.md)
  - [02 文献解析、存储、召回与寻踪](docs/architecture/functional/02-literature-evidence.md)（原 `docs/architecture.md`，已归类为功能架构）
  - [03 单一 Runtime 与会话](docs/architecture/functional/03-runtime-session.md)
  - [04 共用的本地工具](docs/architecture/functional/04-shared-tools.md)
  - [05 数值分析：趋势预测与条件比较](docs/architecture/functional/05-numeric-analysis.md)
  - [06 寻踪、回执与核验](docs/architecture/functional/06-provenance-receipts.md)
  - [07 独立评测与封存真值](docs/architecture/functional/07-evaluation.md)
  - [08 数据与契约](docs/architecture/functional/08-data-and-contracts.md)
  - [09 View Artifact（交互式输出工件）](docs/architecture/functional/09-view-artifacts.md)
  - [10 RAG / 检索问答（拆细）](docs/architecture/functional/10-rag-pipeline.md)
- [docs/decisions.md](docs/decisions.md)：关键决策记录（为什么新开项目、为什么这样选型）
- [docs/sources.md](docs/sources.md)：语料清单、metadata 完整性、许可与来源
- [docs/roadmap.md](docs/roadmap.md)：下一步路线与未完成边界
- [docs/archive.md](docs/archive.md)：旧仓库的归档位置与可复用资产

## 重建语料（可选）

```powershell
python -m co2pr_nb init --db data\notebook.sqlite
python -m co2pr_nb import-zotero --db data\notebook.sqlite \
  --mapping E:\CO2PR\docs\CO2PR-686-PDF-first\zotero-mapping.csv \
  --screening E:\CO2PR\docs\CO2PR-686-PDF-first\screening-review.csv \
  --zotero-db C:\Users\16976\Zotero\zotero.sqlite \
  --results E:\CO2PR\docs\CO2PR-686-PDF-first\results.jsonl \
  --report artifacts\import-report.json
```

或直接运行 `powershell -ExecutionPolicy Bypass -File scripts\rebuild_corpus.ps1`。

## 仓库结构

```text
CO2PR-Notebook/
├── co2pr_nb/            # Python 包（仅标准库 + Poppler）
│   ├── db.py            # SQLite schema 与连接
│   ├── ingest.py        # Zotero 只读导入 / 本地 PDF 添加
│   ├── parse.py         # Poppler 解析、版本化、分块
│   ├── textnorm.py      # 中英术语别名、FTS 查询、摘录窗口
│   ├── retrieval.py     # FTS5 BM25 + 范围 + 重排
│   ├── qa.py            # 证据摘录 / 可选 LLM 归纳 / 引用绑定
│   ├── llm.py           # DeepSeek 调用边界
│   ├── provenance.py    # trace / verify
│   ├── server.py        # 本地 HTTP 服务 + API + PDF 只读服务
│   └── web/index.html   # 单页工作台
├── tests/test_core.py   # 单元测试（含最小 PDF、篡改检测、LLM 伪造引用测试）
├── docs/                # 架构、决策、语料、路线、归档
├── scripts/             # 重建语料脚本
├── data/                # SQLite 与上传副本（Git 忽略）
└── artifacts/           # 导入报告、日志与验证产物（Git 忽略）
```

## 旧仓库如何处理

旧仓库 `E:\CO2PR`（最后一次提交 `145b811`）保留为归档：其中的文献获取工具、686 筛选台账、Zotero 工作流、架构演进记录都不删除。本仓库只通过只读方式复用其中的 `zotero-mapping.csv` / `screening-review.csv` / `results.jsonl` 与 Zotero 原始 PDF；不复用旧代码路径，避免历史耦合。详见 [docs/archive.md](docs/archive.md)。
