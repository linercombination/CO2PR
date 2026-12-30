# 最终模块实现表

日期：2026-12-31  
状态：**最终目标实现**（选型与方案已定；现有 v0.1 文献证据闭环作为基础保留，按此表实现/替换）。  
关联：[整体架构](../architecture/overall.md)、[RAG 最终方案](../architecture/functional/10-rag-pipeline.md)、[View Artifact](../architecture/functional/09-view-artifacts.md)、[模块复用/二开总表](module-reuse-matrix.md)、[当前状态与差距](../status.md)、[决策记录](../decisions.md)。

## 0. 模块总览

![整体架构](../architecture/diagrams/overall.png)

```mermaid
flowchart TB
  subgraph L1["交互与入口"]
    S01["S01 Open Notebook 二开 UI"]
    S02["S02 FastAPI 后端"]
  end
  subgraph L2["Runtime 与检索"]
    S03["S03 LangGraph Runtime"]
    S08["S08 RAG / 检索问答（R01–R16）"]
  end
  subgraph L3["文献、数值与输出"]
    S04["S04 MinerU 解析"]
    S05["S05 Zotero / SI / 源表导入"]
    S07["S07 证据链 / 寻踪 / 核验"]
    S09["S09 数值 / 时序"]
    S10["S10 View Artifact（Flint）"]
  end
  subgraph L4["数据、评测与保障"]
    S06["S06 SQLite + FTS5 + FAISS + 文件系统"]
    S11["S11 观测 / 评测"]
    S12["S12 测试 / 文档 / 复现"]
    S13["S13 安全 / 边界"]
  end
  S01 --> S02 --> S03
  S03 --> S08
  S03 --> S09
  S03 --> S10
  S08 --> S04
  S04 --> S05
  S08 --> S07
  S09 --> S10
  S08 --> S06
  S09 --> S06
  S07 --> S06
  S11 --> S07
  S13 -.-> S06
```

## 1. 系统模块最终实现

| 模块 | 最终实现 | 关键技术/组件 | 数据/接口与输出 |
| --- | --- | --- | --- |
| **S01 交互工作台** | 二开 Open Notebook 前端（Next.js/React），只做 UI；后端调用我们的 FastAPI；保留/实现 citation 卡片、页码、原文 PDF 跳页、trace/verify；新增 ArtifactRenderer（chart/table/form/timeline/evidence） | Open Notebook（MIT）；React；Flint `<FlintChart>`；React 表格/JSON Schema 表单；Open Notebook 的 notebook/source/chat UI | 调 `/api/ask`、`/api/session`、`/api/sources`、`/api/trace`、`/api/verify`、`/api/artifacts`、`/api/review`、`/pdf/<sha>`；不持有事实源/RAG 实现 |
| **S02 后端 API** | FastAPI 统一收口现有 CLI/HTTP 能力 + Open Notebook 接口；Pydantic 请求/响应模型；OpenAPI；错误语义与旧接口兼容 | FastAPI、Uvicorn、Pydantic；可选 SSE/流式（长任务） | `/api/ask {question, scope, mode}` → `{session_id,status,mode,answer,claims,citations,artifacts?,retrieval,note,langsmith_run_id}`；`/api/session`、`/api/trace`、`/api/verify`、`/api/sources`、`/api/source/<id>`、`/api/upload`、`/api/artifacts`、`/api/review`、`/pdf/<sha>` |
| **S03 Agent Runtime** | LangGraph 编排：`load_session → plan_query → route → literature/numeric/metadata → tool nodes → synthesize/evidence → validate_citations → persist → finalize`；显式 State、预算、工具 allowlist、检查点、human-in-the-loop interrupt；thread_id=session_id | LangGraph（MIT）；`langgraph-checkpoint-sqlite` 独立库；LangSmith tracing；确定性工具节点；模型只在 plan_query/synthesize | State：session_id/thread_id、question、scope、mode、filters、subqueries、evidence_ids、claims、artifacts、budget、trace_id、status；业务状态仍写 `sessions/claims/citations/retrieval_log/receipts` |
| **S04 文献解析** | MinerU 主解析，Poppler 基线/回退；输出 `parse_units`（section/paragraph/table/table_cell/figure_caption/equation/bbox）；`parse_version` 版本/配置/覆盖率/OCR 标记；覆盖正文、SI、表格/图注/公式与 OCR 页 | MinerU（Apache 2.0+附加条款；独立 Python 3.12 环境/子进程）；Poppler；MinerU 模型/版本入回执 | `parse_versions`、`parse_units`、`pages`、`chunks`；`parser='mineru'`/`poppler`；页/块/单元格/图注锚点；重解析只新增版本 |
| **S05 文献/元数据导入** | Zotero 只读 metadata + mapping/screening/results 导入 `sources`；正文/SI/源表 artifact 导入（role/版本/许可/来源/回执）；SHA-256 校验；不写 Zotero、不改原件 | Zotero SQLite（immutable 只读）、zotero-cli/MCP；CSV/JSONL 台账；SHA-256 | `sources`（146 篇已入库；title/authors/year/venue/doi/abstract/decision/reason/reading_scope/tags/metadata_source）；`artifacts`（sha256/source_id/filename/role/size/storage_kind/storage_uri/current_parse_id/kind/media_type/version/license/source_ref） |
| **S06 存储/索引** | SQLite 单项目库 + FTS5 + FAISS 向量；原件留文件系统（Zotero 路径只读 / 上传副本 `data/sources/<sha>.pdf`）；LangGraph 检查点独立 SQLite；评测真值独立 sealed 存储；`output_artifacts` 存视图工件 | SQLite WAL、FTS5、FAISS、bge-m3；文件系统/对象存储；PostgreSQL 仅在规模化时迁移 | 表（22）：`meta/sources/artifacts/artifact_source/parse_versions/parse_units/pages/chunks/chunks_fts/chunk_embeddings/evidence_span/sessions/claims/citations/retrieval_log/receipts/tool_calls/human_reviews/science_run/science_source/science_observation/output_artifacts`；向量：`chunk_embeddings` 存 chunk_uid↔vector/model/version/dim，FAISS 存向量（可重建） |
| **S07 证据链/寻踪/核验** | 自研：`claim → citation → evidence_span → chunk → parse_unit → parse_version → artifact SHA → source`；trace/verify/sha 重算/重抽页/quote 校验；回执 + LangSmith run_id；人工复核写 `human_reviews` | 自研 `co2pr_nb/provenance.py`；LangSmith 旁路 trace；本地 receipts/verify 权威 | `evidence_span`（parse_id/chunk_uid/locator/char/bbox/page/quote/quote_hash/sha）；`citations`；`receipts`（kind/payload_sha256）；verify 报告 |
| **S08 RAG/检索问答** | 见第 2 节 R01–R16：MinerU 结构 chunk + FTS5 BM25 + bge-m3/FAISS dense → RRF(k=60) → bge-reranker-v2-m3 → MMR/多篇覆盖 → 扩窗 → evidence/LLM claims + citation 校验 | SQLite FTS5；bge-m3；FAISS；bge-reranker-v2-m3；LangGraph；LangSmith；DeepSeek | `/api/ask` 返回 claims/citations；`retrieval_log`/`evidence_span`；无命中 `insufficient_evidence`；LLM 失败回退 evidence |
| **S09 数值/时序** | `science_run/science_source/science_observation`；run.ingest/read/query；baselines（persistence/early mean/trend）；Chronos 或 TimesFM/Moirai 零样本基线（必要时选 1 个适配器 AdaPTS/TFMAdapter）；as-of/delay/预测/评分分离；LangGraph numeric 子图 | Chronos/TimesFM/Moirai 官方；scikit-learn/statsmodels/Darts；LangSmith；View Artifact | run 原始值/规范值/缺失/物理行/单位；预测/比较/评分回执；输出 View Artifact；不读未来/真值；不把电池/RUL 结果直接当 CO₂RR 结论 |
| **S10 View Artifact** | 自研 `output_artifacts` + JSON 契约；chart 用 **Flint**；table/form/timeline/evidence 用 React 组件/JSON Schema；digitized_* 单独类型；交互回调后端重算；导出 PNG/SVG/CSV/JSON + provenance | Flint（MIT）；React；JSON Schema form；Flint 语义事件；后端工具重算 | artifact：`artifact_id/type/schema_version/title/data/spec/provenance{run_ids,params,data_hash,tool,flint_version}/interactive`；写 `output_artifacts`；导出带 provenance；人工确认写 `human_reviews` |
| **S11 观测/评测** | LangSmith 作为 trace + 开发集 experiments + 看板；Ragas 做 faithfulness/context 指标；自定义 evaluator：citation support/abstain/scope/trace/verify；最终测试本地 `evals/sealed` + 本地 runner；人工标注独立受保护 | LangSmith；Ragas（Apache-2.0）；自研 evaluator/runner；DeepSeek/LLM-as-judge 仅辅助 | trace：LangGraph 节点/检索候选/模型输入输出/evidence_ids；dataset/experiment；sealed truth 不上传到运行时可见存储；报告含分母/失败清单 |
| **S12 测试/文档/复现** | 保留 7 个单测；新增迁移、MinerU 映射、chunks/evidence、RRF/rerank、LangGraph 节点、FastAPI 契约、artifact schema、LangSmith trace、sealed 隔离、篡改检测测试；文档与代码同步 | pytest/unittest；uv；OpenAPI；LangSmith 实验；Git | `tests/`；`docs/`；历史提交/模型/配置/种子；评测报告；交付说明 |
| **S13 安全/边界** | 本地优先；Zotero 只读；原始 PDF/SI 不整篇发模型或 LangSmith；SHA-256 复核；评测真值运行时不可读；secrets/数据不入 Git；任务/模型/预算可审计 | 本机权限、环境变量、`.gitignore`（data/artifacts/evals 数据与运行记录/.env）、只读连接 | 禁止：直接写 Zotero、把整篇 PDF 给模型、LLM 算数值、模型选证据、测试集调参；允许：开源依赖/二开但保留归属 |

## 2. RAG 子模块最终实现（R01–R16）

| 子模块 | 最终实现 | 采用/参数 | 契约/输出 |
| --- | --- | --- | --- |
| **R01 结构解析与切块** | MinerU parse_units；文字 chunk 约 250–450 词、表格/图注独立、带 section_path/bbox/page；重叠约 40 词；跳过 references/页眉页脚 | MinerU；Poppler 回退 | `chunks`（chunk_uid/parse_id/sha/source/page/char_start/char_end/ordinal/text/unit_type/section_path/bbox）；解析版本固定 |
| **R02 元数据/过滤** | 召回前过滤 scope、role、decision、year、venue、section_type、低文本/OCR；条件写入回执/trace | SQLite+FTS5；Zotero metadata | filter 对象入 `sessions`/receipt；默认排除 exclude/pending；SI 可开关 |
| **R03 查询理解/路由** | LangGraph `plan_query`：语言/意图/数值与时长约束抽取/中英术语改写/1–3 条英文查询/复杂问题按篇或维度拆子查询；规则+LLM 双路，失败回退别名；记录 prompt/model | LangGraph；LangSmith；DeepSeek；领域别名表 | `query_plan` 写状态与 trace；原问题保留；只用于召回/规划 |
| **R04 稀疏索引/BM25** | SQLite FTS5 `porter unicode61 remove_diacritics 2`；chunk 级；BM25 top 100 | SQLite FTS5 | 候选 chunk_uid/score/matched_terms；sparse 分支 |
| **R05 向量索引/Embedding** | bge-m3（1024 维）离线 embedding；FAISS IndexFlatIP（HNSW 为可选索引类型）；SQLite 存 chunk_uid↔vector；模型/版本/维度入库；索引可重建 | BAAI/bge-m3；FAISS；multilingual-e5-base 仅备选对比 | `chunk_embeddings`/FAISS index；dense top 100；中文/跨语言召回 |
| **R06 候选召回** | BM25 top 100 + dense top 100（先 metadata filter）；候选含 chunk_uid/score/来源/匹配词 | FTS5 + FAISS | 候选写入 `retrieval_log`；可回放/评测 |
| **R07 融合** | RRF（k=60）；初始 BM25/dense 0.5/0.5；参数入回执 | 自实现 RRF | 融合排名/分数；可解释/可调 |
| **R08 重排** | top 40 → bge-reranker-v2-m3；保留确定性增强（数值/时长 proximity、标题/章节/表格/图注、精确短语、主文优先）；最终 6–8 条 | BAAI/bge-reranker-v2-m3；确定性特征 | rerank 分数/版本/延迟入 trace；硬性数值约束优先 |
| **R09 去重/多样性/多篇覆盖** | 重叠窗口合并；每篇 ≤3；MMR λ=0.7；多篇题每篇 ≥1（LangGraph 按篇子查询）；同一段不重复计分 | 自实现 MMR；LangGraph 子图 | 多样性/覆盖写入 trace；最终证据列表 |
| **R10 扩窗/上下文组装** | 命中块→父块/同章节/同页邻块；evidence_span 存 locator/char/bbox/page/parse_id；每条 500–900 字符；6–8 条、约 4–6k tokens；按论文分组；不可信数据分隔符；保留相反证据 | 自研；LangGraph state | `evidence` 列表（id/title/doi/page/section/quote/bbox）；上下文预算 |
| **R11 生成/证据摘录** | evidence 模式（不调用 LLM，原文摘录）；llm 模式（DeepSeek）JSON：claims[{text,evidence_ids}]+unsupported[]；只接受给定 evidence_id；无有效 claim 回退/abstain；按问题语言回答；不引用外部知识、不普适化 | DeepSeek；LangGraph synthesize；LangSmith trace | `claims/citations`；`status`（answered/partial/evidence_only/insufficient_evidence）；`note` 回退原因 |
| **R12 引用校验/寻踪/核验** | claim→citation→evidence_span→chunk→parse_units→parse_version→artifact SHA→source；verify 重算 SHA、重读/重抽页、核对 quote/bbox/page；回执 `langsmith_run_id`；人工复核 `human_reviews` | 自研 evidence chain；LangSmith 旁路 trace | `evidence_span`/`citations`/`receipts`；`verify` 报告；OCR/低文本 warning；interpretation_verified=false |
| **R13 失败处理/覆盖说明** | 零命中→insufficient_evidence + 已检索范围/覆盖/低文本页；OCR/低文本 warning；模型/网络/JSON 失败→回退 evidence+note；无效引用丢弃；不静默换源 | 自研；LangSmith 状态 | `status/reason/note`；检索范围与覆盖统计；不声称“文献没有” |
| **R14 多跳/跨篇** | LangGraph 有界子图：decompose→per-paper/per-facet retrieve→merge→synthesize；最多 2–3 跳/子查询；每篇至少 1 条；预算/停止条件入回执 | LangGraph；LangSmith trace | 多篇 claims 各自绑定证据；子查询/预算记录；按篇覆盖 |
| **R15 表格/图注/SI/numeric 路由** | 表格独立 chunk（表头/单元格/坐标/caption）；图注独立；SI role=si 可检索；数值/时长/趋势/比较路由 run.query/forecast/compare → View Artifact；数字化单独 artifact + 人工确认 | MinerU；Flint；run store | table/caption chunks；numeric 结果转 View Artifact；数字化带原图/校准/误差/审核 |
| **R16 评测/迭代** | 30–50 条冻结问题（单篇/机制/跨篇/数值/无据/低文本/表格）；标注答案要点+必引证据；LangSmith dev experiments + Ragas（faithfulness/context precision/recall）+ 自定义 evaluator（citation support/abstain/scope）；最终测试本地 sealed | LangSmith；Ragas；本地 runner | 指标：Recall@k/MRR/nDCG、citation support、faithfulness、abstain 正确率、scope、trace 完整性、verify、延迟；测试集只评不调参 |

## 3. 最终运行栈

- 后端：Python 3.12（uv）：FastAPI/Uvicorn、Pydantic、LangGraph、langgraph-checkpoint-sqlite、LangSmith、SQLite（WAL）、FAISS、bge-m3/bge-reranker-v2-m3（或通过模型服务）、Ragas。
- 解析：MinerU（独立环境/子进程，建议 Python 3.12）；Poppler 回退；无 GPU 时使用 CPU。
- 前端：Open Notebook fork（Node/Next.js/React）；Flint；React 表格/JSON Schema 表单。
- 模型：DeepSeek 仅用于 query planning/synthesis；LangSmith 云端（毕设；如需本地换 Langfuse 自托管）；不把整篇 PDF/评测真值发给模型。
- 存储：`data/notebook.sqlite`（事实源/索引/会话/回执）+ 文件系统原件 + FAISS 向量索引（可重建）+ `data/langgraph-checkpoints.sqlite` + `evals/sealed`（独立）。

## 4. 最终数据事实源与边界

- **事实源**：原始 PDF/SI/源表文件（SHA-256）+ 项目 SQLite 中的 `sources/artifacts/parse_units/evidence_span/sessions/claims/citations/receipts/science_run/observation/output_artifacts`。
- **派生可重建**：FTS5、FAISS 向量、pages/chunks（可随 parse_version 重建）。
- **非事实源**：LangSmith（观测/实验）、LangGraph checkpoint（执行状态）、Open Notebook 前端/其自带库、Flint 渲染结果。
- **隔离**：评测真值/人工标注只放本地 `evals/sealed`，运行时/检索/模型/LangSmith 数据集不可读；测试集只评不调参。

## 5. 当前状态（v0.1）

当前只实现文献证据闭环：146 篇导入（SHA 146/146）、SQLite + FTS5/BM25、中英别名、证据摘录（离线）/可选 DeepSeek 归纳（claims 校验、失败回退）、trace/verify（重算 SHA + 重读/重抽页）、CLI 与临时单页 Web、7 个单测通过。S01–S13 中除文献路径的 v0.1 子集外均为目标；Open Notebook UI、FastAPI、LangGraph、LangSmith、MinerU/`parse_units`、FAISS/bge-m3/reranker、`evidence_span` 独立表、`science_*`、`output_artifacts`/Flint、sealed 评测尚未实现。逐项差距见 [status.md](../status.md)。
