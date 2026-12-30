# 功能架构 10：RAG / 检索问答（最终方案）

日期：2026-12-31  
性质：**最终目标方案**（终态设计）。  
关联：[02 文献证据](02-literature-evidence.md)、[03 Runtime](03-runtime-session.md)、[09 View Artifact](09-view-artifacts.md)、[module-reuse-matrix](../../implementation/module-reuse-matrix.md)、[验收与风险](../../acceptance.md)。

## 1. 最终技术栈（RAG 视角）

- 解析：**MinerU** 产出 `parse_units`（section/paragraph/table/caption/equation/bbox），Poppler 作回退/校验。
- 切块：结构感知 chunk（约 250–450 词；表格/图注独立；带 section_path/bbox）；证据引用锚到 `evidence_span`。
- 检索：**SQLite FTS5/BM25** 稀疏召回 + **FAISS + bge-m3** 稠密召回；RRF 融合；**bge-reranker-v2-m3** 重排；MMR + 每篇上限。
- 编排：**LangGraph** 把 RAG 拆成确定性节点；LLM 只做 query planning（可选）与 synthesis；不选证据、不算数值。
- 观测/评测：**LangSmith** trace + 开发集 experiments + **Ragas**；最终测试真值本地 `evals/sealed`。
- 存储：SQLite 存元数据/索引/证据链/回执；FAISS 存可重建向量索引；原件在文件系统。
- 输出：文本/claims/citations；数值/表格 → View Artifact（Flint 渲染），不交给 LLM 算数。

## 2. RAG 最终流水线

![RAG 最终流水线](../diagrams/rag.png)

**图解读**：图按“检索—生成—关键边界”自上而下阅读：查询规划后并行做 BM25 与 Dense 召回，经 RRF 融合、Rerank 重排与 MMR 去重；命中块扩窗后进入证据综合与 claims 校验，只有通过校验的 claim 才进入答案与引用。第三段列出三条关键边界：表格与 SI 单独路由，缺少证据时 abstain，数值计算转到 `run.*` 工具而非由 LLM 完成。图中只保留检索与生成的骨架，模型、参数、失败处理与错误细节以正文为准，图内不放说明块或字段清单。

```mermaid
flowchart TD
  Q["问题"] --> PL["Query Planner（规则+LLM）<br/>意图/语言/范围/数值约束/查询改写/分解"]
  PL --> F["范围/元数据过滤<br/>scope · role · decision · year · section · OCR"]
  F --> BM["BM25（FTS5）top 100"]
  F --> DN["Dense（bge-m3 + FAISS）top 100"]
  BM --> RRF["RRF 融合（k=60）"]
  DN --> RRF
  RRF --> RR["bge-reranker-v2-m3 top 40"]
  RR --> DIV["去重 · 每篇≤3 · MMR（λ=0.7）· 多篇覆盖"]
  DIV --> EXP["父块/章节/页扩窗 · evidence_span"]
  EXP --> CTX["上下文组装 6–8 条 / 约 4–6k tokens"]
  CTX --> GEN["证据摘录 或 LLM 归纳<br/>claims JSON + evidence_ids"]
  GEN --> VAL["引用校验：无效 claim 丢弃/回退/abstain"]
  VAL --> PERSIST["sessions/claims/citations/receipts<br/>+ LangSmith trace_id"]
  PL -. 数值/时长计算 .-> NUM["run.query / forecast / compare → View Artifact"]
  EXP -. 表格/图注/SI .-> TAB["表格/图注独立索引 + role 过滤"]
  VAL --> OUT["答案 + 引用 + 可选 Artifact"]
```

## 3. 子模块最终实现

| 子模块 | 最终实现 | 采用/参考（语料/外部） | 说明 |
| --- | --- | --- | --- |
| **R01 结构解析与切块** | MinerU `parse_units`：section/paragraph/table/table_cell/figure_caption/equation；chunk 约 250–450 词，带 section_path/bbox/page/parse_id；表格与图注独立；重叠约 40 词；跳过参考文献/页眉页脚 | 采用 MinerU；Poppler 回退；F0329 文献挖掘参考 | 表格不摊平；图内数值不靠 OCR 猜；解析版本化 |
| **R02 元数据/过滤** | 过滤字段：scope(all/core/topic/method/background/source)、role(main/SI/source_data)、decision、year、venue、section_type、低文本/OCR；过滤在召回前做并写回执/trace | SQLite+FTS5；Zotero metadata | 默认排除 exclude/pending；SI 单独可控 |
| **R03 查询理解/路由** | LangGraph `plan_query`：语言检测、意图（单篇事实/机制/跨篇比较/数值/元数据/无据）、数值/时长约束抽取（`over 100 h`、`200 mA cm-2`）、中英术语改写、1–3 条英文查询；复杂问题按论文/维度拆子查询；规则+LLM 双路，LLM 失败回退别名表；记录 prompt/model | LangGraph；LangSmith；F0555/F0538 路由参考 | LLM 只用于召回规划，不用于回答；原问题保留 |
| **R04 稀疏索引/BM25** | SQLite FTS5 `porter unicode61 remove_diacritics 2`；chunk 级；BM25 top 100；必要时字段加权/精确短语 | SQLite FTS5 | 精确术语、缩写、数字强；作为混合检索 sparse 分支 |
| **R05 向量索引/Embedding** | **bge-m3**（中英跨语言，1024 维）；离线批量 embedding；向量存 FAISS（IndexFlatIP，后续可 HNSW）；SQLite 存 chunk_uid→vector_id；模型/版本/维度入库；索引可重建 | BAAI/bge-m3；FAISS；multilingual-e5-base 作为备选对比 | 中文问题、同义表达、跨语言召回；不把向量库当事实源 |
| **R06 候选召回** | BM25 top 100 + dense top 100（均先过滤）；候选含 chunk_uid/score/来源/匹配词 | FTS5 + FAISS | 记录候选与分数，供评测/调试 |
| **R07 融合** | **RRF（k=60）**；初始 BM25/dense 等权；融合参数写入回执；后续可按开发集调权重 | 自实现 RRF（简单、可解释） | 不做黑盒 rerank pipeline |
| **R08 重排** | top 40 交 **bge-reranker-v2-m3** cross-encoder；保留确定性增强：数值/时长 proximity、标题/章节/表格/图注、精确短语、主文优先；最终 6–8 条 | BAAI/bge-reranker-v2-m3；确定性特征 | 记录 rerank 版本/延迟；硬性数值约束在 rerank 中优先 |
| **R09 去重/多样性/多篇覆盖** | 重叠窗口合并；每篇 ≤3；MMR λ=0.7；多篇问题强制每篇至少 1 条证据（LangGraph 按篇子查询）；不把同一段多 chunk 重复计分 | 自实现 MMR；LangGraph 子图 | 避免 top-k 被一篇论文占满；跨篇对比必须每篇有据 |
| **R10 扩窗/上下文组装** | 命中块扩到父块/同章节/同页邻块；evidence_span 存 locator/char_start/char_end/bbox/page/parse_id；每条约 500–900 字符；总数 6–8 条、约 4–6k tokens；按论文分组；原文用不可信数据分隔符；保留相反证据 | 自研；LangGraph state | 不把整页/整篇给模型；跨页不拼假引用 |
| **R11 生成/证据摘录** | `evidence` 模式（不调用 LLM，直接原文摘录）；`llm` 模式（DeepSeek）输出 JSON：`claims[{text,evidence_ids}]` + `unsupported[]`；只接受给定 evidence_id；无有效 claim 回退/abstain；用问题语言回答；不引用外部知识、不把单次实验普适化 | DeepSeek；LangGraph `synthesize`；LangSmith trace | 数值计算/趋势只走工具；引用是强约束，不是装饰 |
| **R12 引用校验/寻踪/核验** | claim→citation→evidence_span→chunk→parse_units→parse_version→artifact SHA→source；verify 重算 SHA、重读/重抽页、核对 quote/bbox/page；回执写 `langsmith_run_id`；人工复核写入 `human_reviews` | 自研证据链；LangSmith 旁路 trace | 引用精确子串；OCR/低文本 warning；模型回答默认 interpretation_verified=false |
| **R13 失败处理/覆盖说明** | 零命中 → `insufficient_evidence` + 已检索范围/覆盖/低文本页；OCR/低文本页标记；模型/网络/JSON 失败 → 回退证据摘录 + note；失效/越界引用丢弃；不静默换源 | 自研；LangSmith 记录状态 | 未命中≠文献不存在；不把解析失败当结论 |
| **R14 多跳/跨篇** | LangGraph 有界子图：`decompose → per-paper/per-facet retrieve → merge → synthesize`；最多 2–3 跳/子查询；每篇至少 1 条证据；预算/停止条件入回执；比较题按篇/按维度组织 | 采用 LangGraph；LangSmith trace；F0555/F0538/F0562/F0566 流程参考 | 检索循环由代码/图控制，不由 LLM 自由循环 |
| **R15 表格/图注/SI/numeric 路由** | MinerU 表格独立 chunk（表头/单元格/坐标/caption）；图注独立；SI role=si 独立索引可过滤；数值/时长/趋势/比较路由 `run.query/forecast/compare` → View Artifact；数字化单独 artifact（人工确认） | MinerU；Flint；run store；F0184/F0110/F0030 领域参考；F0588/F0664 代码参考 | LLM 不算数；表内数值不得凭空归一化；数字化不是原始观测 |
| **R16 评测/迭代** | 30–50 条冻结问题（单篇/机制/跨篇/数值/无据/低文本/表格）；标注答案要点+必引证据；LangSmith dev experiments + Ragas（faithfulness/context precision/recall）+ 自定义 evaluator（citation support/abstain/scope）；最终测试本地 sealed | 采用 LangSmith、Ragas；F0606/F0656/F0585/F0561/F0566 评测设计参考 | 指标含分母/失败清单；测试集只评不调参；LLM-as-judge 仅辅助 |

## 4. 关键参数（最终默认值）

| 项 | 默认 |
| --- | --- |
| retrieval chunk | 约 250–450 词；表格/图注独立；重叠约 40 词 |
| BM25 / dense 候选 | 各 top 100；先 metadata filter |
| 融合 | RRF k=60，初始 0.5/0.5 |
| 重排 | top 40 → bge-reranker-v2-m3 |
| 多样性 | 每篇 ≤3；MMR λ=0.7；多篇题每篇 ≥1 |
| 最终证据 | 6–8 条；每条约 500–900 字符；context 约 4–6k tokens |
| 生成 | evidence 模式或 claims JSON + evidence_ids；≤8 claims；无效引用丢弃 |
| 检索预算 | 单查询 ≤100+100 候选；子查询 ≤3；总证据 ≤8 |
| 数值约束 | 保留原数字/单位/比较词；proximity/约束 boost；计算走工具 |
| 失败 | 无命中 insufficient_evidence；模型失败回退；不伪造 |

## 5. LangGraph 的 RAG 子图（最终形态）

```text
load_session → plan_query → route
  ├─ literature: retrieve_bm25 + retrieve_dense → rrf → rerank → diversify
  │              → expand → assemble_context → synthesize/evidence
  │              → validate_citations → persist → finalize
  ├─ numeric:    run.query(as-of,delay) → forecast/compare → artifact → persist
  └─ metadata:   sources/parse queries → persist
```

- 状态：`session_id/thread_id`、question、scope、mode、filters、subqueries、evidence_ids、claims、artifacts、budget、trace_id、status。
- 工具：`evidence.search/read/excerpt`、`provenance.trace/verify`、`run.*`、`forecast.*`、`compare.*`、`artifact.*`；工具确定性、不调用 LLM、不读评测真值。
- checkpoint：`langgraph-checkpoint-sqlite` 独立库；业务状态仍以 `sessions/claims/citations/receipts` 为准。
- 人工节点：View Artifact 表单/引用复核通过 LangGraph interrupt/恢复（或后端 review）挂起，不自动通过。

## 6. 为什么这是最终最优（而不是别的）

- **混合检索**：BM25 对精确术语/数字/缩写强；bge-m3+FAISS 对中文/跨语言/同义表达强；RRF+reranker 兼顾召回和精度，适合英文论文+中文提问。
- **结构感知 + evidence_span**：MinerU 的表格/图注/bbox + 精确子串引用，是“可回查”的关键；纯向量切块会丢表格/页码/上下文。
- **模型受约束**：LLM 只做 query planning 和 evidence-grounded synthesis；检索、融合、重排、数值、校验全部确定性；避免“看起来合理但无据”的回答。
- **Agent 编排**：LangGraph 显式状态/节点/预算/检查点；多跳/跨篇由子图控制，不让 ReAct 自主循环。
- **评测隔离**：LangSmith 做 dev/追踪，sealed truth 本地隔离；Ragas + 自定义引用/弃答指标；不会用测试集调参。
- **不选**：纯向量 RAG（丢精确/页码/数值）、黑盒 RAG 框架当核心（无法保证证据/评测契约）、LLM 直接生成图表数据/计算结果（会幻觉）、把整篇 PDF 传给模型。
