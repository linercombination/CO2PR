# 功能架构 10：RAG / 检索问答（拆细）

日期：2026-12-31  
状态：R0 部分已实现（FTS5/别名/证据摘录/引用）；R1–R3 规划。  
关联：[02 文献证据](02-literature-evidence.md)、[03 Runtime](03-runtime-session.md)、[09 View Artifact](09-view-artifacts.md)、[module-reuse-matrix](../../module-reuse-matrix.md)、[development-plan](../../development-plan.md)。

## 1. RAG 流水线

```mermaid
flowchart LR
  P["MinerU/Poppler 解析"] --> C1["R01 结构解析/切块"]
  C1 --> C2["R02 元数据/过滤"]
  Q["问题"] --> R03["R03 查询理解/路由"]
  R03 --> R04["R04 FTS5/BM25"]
  R03 --> R05["R05 向量索引"]
  C2 --> R04
  C2 --> R05
  R04 --> R06["R06 候选召回"]
  R05 --> R06
  R06 --> R07["R07 RRF/融合"]
  R07 --> R08["R08 重排"]
  R08 --> R09["R09 去重/多样性"]
  R09 --> R10["R10 扩窗/上下文"]
  R10 --> R11["R11 证据摘录/LLM 归纳"]
  R11 --> R12["R12 引用校验/寻踪"]
  R13["R13 失败/覆盖/回退"] --- R03
  R13 --- R11
  R14["R14 多跳/跨篇（LangGraph）"] --- R03
  R15["R15 表格/图注/SI/numeric 路由"] --- R03
  R16["R16 评测/迭代"] --- R08
  R16 --- R11
```

## 2. 子模块拆解（沿用模块复用/二开总表样式）

| 子模块 | 当前自研状态 | 语料内已有工作（可参考/可复用） | 外部可复用/二开候选 | 建议 / 决定 / 阶段 |
| --- | --- | --- | --- | --- |
| **R01 结构解析与切块** | 🟡 Poppler 页文本；约 900 字符段落 chunk；无 bbox/表格/图注/OCR | F0329 CO₂RR 文献挖掘/NER（[CO2RR_NER](https://github.com/KIST-CSRC/CO2RR_NER)）；无文档版面解析 | ★ [MinerU](https://github.com/opendatalab/MinerU)（Apache 2.0+附加条款）；备选 PaddleOCR-VL、Docling | R0：MinerU `parse_units`（section/paragraph/table/caption/equation）+ 结构感知 chunk（约 200–450 词；表格独立；图注独立；section_path）；Poppler 回退 |
| **R02 元数据/过滤** | 🟡 scope 已支持 all/core/topic/method/background/source；role/year/section/OCR 过滤未做 | 语料无数据库实现；F0329/F0561 可参考文献组织 | SQLite+FTS5；PostgreSQL（后置） | R0：增加 role(main/SI/source_data)、year、decision、section_type、低文本/OCR 过滤；过滤写回执/LangSmith trace |
| **R03 查询理解/路由** | 🟡 中英领域别名/缩写、停用词、数值-时长 proximity；无意图路由/LLM rewrite/分解 | F0555 IM-Chat、F0538 Med.ai ASK 的问答/路由可参考；RAG 类 agent 论文 | LangGraph 节点、LangSmith；可选 LLM query rewrite/翻译 | R0：规则意图分类（单篇/比较/数值/无据/元数据）、语言检测、数值约束解析、别名扩展；R2：LLM query rewrite/翻译/多跳分解（记录 prompt/model/版本，只用于召回） |
| **R04 稀疏索引/BM25** | ✅ SQLite FTS5 `porter unicode61` + BM25；中英别名 | 无直接可复用；F0633/F0615 是时序检索增强，非文本 RAG | SQLite FTS5（现成） | R0 保留；不急着换引擎；FTS5 参数/分词器版本入库 |
| **R05 向量索引/Embedding** | ⬜ 未实现 | 无直接文档 RAG 工作；时序基础模型论文可参考 embedding/检索增强思路 | ★ bge-m3 / multilingual-e5-base 候选；sqlite-vec / FAISS；Ollama/本地 embedding（可选） | R1：离线 embedding + 向量表；先 20–30 题对比；CPU 延迟实测；向量库可重建、不作事实源 |
| **R06 候选召回** | ✅ FTS5 BM25 top-160；单查询 | — | sqlite-vec/FAISS（R1） | R0：BM25 top 50–100 + metadata filter；R1：BM25 + dense 各 top 50–100；候选/分数写 `retrieval_log` |
| **R07 融合** | ⬜ 未实现 | — | RRF（可自实现，几十行）；LlamaIndex/LangChain 参考 | R1：RRF k=60 或权重（先 0.5/0.5）；记录融合参数；评测决定是否保留 dense |
| **R08 重排** | ✅ 确定性重排（术语覆盖/标题/数值-时长 proximity/去重/每篇上限）；无 cross-encoder | F0631/F0598/F0662 等基础模型对比可参考评测方法 | ★ bge-reranker-v2-m3 / small（R1 候选）；规则重排继续保留 | R0 保留确定性；R1 对 top 20–30 加 cross-encoder，记录延迟；有提升才启用 |
| **R09 去重/多样性/多篇覆盖** | 🟡 同源前缀去重、每篇≤3；无 MMR/多篇强制覆盖 | 多篇比较 benchmark 可参考（F0561/F0606） | 自实现 MMR；LangGraph 子查询 | R0：重叠窗口合并 + per-paper cap；R1：MMR（λ≈0.7）；R2：多篇问题每篇至少一条证据、每篇独立子查询 |
| **R10 扩窗/上下文组装** | 🟡 chunk 内约 420 字符摘录；无父块/章节扩窗、无 section/bbox | — | 自研；LangGraph state | R0：命中块→同章节/页邻块扩窗；evidence_span（locator/bbox/char range）；6–8 条证据，约 3–5k tokens；PDF 文本用不可信数据分隔符 |
| **R11 生成/证据摘录** | ✅ 离线证据摘录（默认）；可选 DeepSeek 归纳；claims 绑定/回退 | F0555/F0564 等 agent 的 RAG/工具用法；F0538 问答流程 | LangGraph `synthesize` 节点；LangSmith trace；DeepSeek | R0：统一 claims JSON schema + evidence_id 强绑定 + abstain；保留 evidence 模式；LLM 只归纳，不选证据/不算数；R1/R2 多篇/比较/中文回答 |
| **R12 引用校验/寻踪/核验** | ✅ claim→citation→chunk→parse→sha→source；trace/verify；页/chunk 级 | 无直接；F0506/F0507/F0558 的 tool trace 参考 | LangSmith（旁路 trace）；本地自研 evidence chain | R0：新增 `evidence_span`、parse_units/bbox；verify 重算哈希/重抽页；回执写 `langsmith_run_id`；人工复核表单后续 |
| **R13 失败处理/覆盖说明** | 🟡 零命中→insufficient_evidence；LLM 失败→回退并 note；低文本页有标记；缺答案级覆盖统计 | — | 自研；LangSmith 记录错误/状态 | R0：无命中给出已检索范围/覆盖/低文本页；OCR/低文本 warning；模型/网络/JSON失败统一 note；不把未命中写成不存在 |
| **R14 多跳/跨篇** | ⬜ 未实现 | F0555 IM-Chat、F0538 Med.ai ASK、F0562 Agent Laboratory、F0566 GTA 可参考 agent 流程/评估 | LangGraph 子图/循环（有界）；LangSmith trace | R2：LangGraph 有界 decompose/retrieve/merge；跨篇问题每篇覆盖；最多 2–3 跳；预算/停止条件入回执；“比较 A/B”按篇/按维子查询 |
| **R15 表格/图注/SI/numeric 路由** | ⬜ 未实现（当前只有正文 PDF，role=main） | F0184/F0110/F0030 的 EIS/DRT 图、F0588/F0664 的代码/图表可参考；无 CO₂RR 表格 RAG 代码 | MinerU（表格/图注）；Flint（图表 artifact）；run store（数值） | R2：表格独立 chunk（表头/单元格/坐标）；图注独立；SI role 可检索；数值/时长计算路由 `run.query/forecast/compare` → View Artifact，不交给 LLM；数字化另做 artifact |
| **R16 评测/迭代** | ⬜ 7 单测+手工 verify；无冻结问题集/RAG 指标 | F0606 TFRBench、F0656 TSFM-Bench、F0585 FETS、F0561 ResearchArena、F0566 GTA、F0563 materials benchmark | ★ LangSmith（dev experiments）+ Ragas（Apache-2.0）；本地 `evals/sealed` runner | R0：30 条 dev 问题+证据标注；R1：Recall@k/引用支持/弃答/verify/延迟对比；R3：LangSmith 报告 + 封存测试；测试集只跑一次、不调参 |

## 3. R0–R3 实施与验收

| 阶段 | 要做 | 验收 |
| --- | --- | --- |
| **R0** | R01 MinerU 结构 chunk；R02 过滤；R03 规则/数值约束；R04 FTS5；R06 BM25；R08 确定性重排；R10 扩窗；R11 claims/evidence；R13 覆盖/回退；R16 30 条 dev 集 | 检索/引用/弃答/verify 有基线；不引入 embedding 也能用；无回归 |
| **R1** | R05 embedding；R07 RRF；R08 cross-encoder；R09 MMR；R03 可选 LLM rewrite；R16 对比实验 | dev 集优于 R0 才保留；记录延迟/模型版本；中文查询改善 |
| **R2** | R14 多跳/跨篇 LangGraph 子图；R15 表格/图注/SI/numeric 路由；R09 多篇覆盖；R11 多篇/比较/中文 | 多篇题每篇有证据；数值题走工具；artifact 可追溯 |
| **R3** | LangSmith experiments/看板、Ragas、封存 test、Agent 对照、失败分析 | 独立测试一次评价；报告含分母/失败清单；无泄漏 |

## 4. 关键参数（初版建议）

- retrieval chunk：约 200–450 词；`section_path`；表格/图注独立；重叠 0–40 词；不跨页硬拼。
- BM25 top 50–100；dense top 50–100；RRF k=60；rerank top 20–30；每篇 ≤2–3 条；最终 6–8 条证据；上下文约 3–5k tokens。
- 证据摘录：句界对齐，精确子串；`evidence_span` 存 page/char/bbox/parse_id；verify 重算。
- 数值/时长约束：保留原数字/单位/比较词；检索时 proximity boost；涉及数值计算走 run store/tools。
- 无命中：`insufficient_evidence` + 范围/覆盖/低文本页说明；不声称“文献没有”。

## 5. 语料内 RAG 相关线索

- **F0633 TimeRAF**（检索增强时序基础模型；[代码](https://github.com/hwanyu112/TimeRAF)）、**F0615 QuiZSF**（检索增强零样本时序；代码待核）：检索增强的时序预测思路，不是文本 RAG，可作为“检索 + 预测”的方法对照。
- **F0555 IM-Chat**（多 agent + tool-calling + RAG）、**F0564 ChemCrow**（[代码](https://github.com/ur-whitelab/chemcrow-public)）、**F0538 Med.ai ASK**、**F0562 Agent Laboratory**、**F0566 GTA**、**F0561 ResearchArena**：科学问答/RAG/Agent 的流程与评测参考；不是可直接替换的文本 RAG 组件。
- **F0606 TFRBench / F0656 TSFM-Bench / F0585 FETS**：评测设计参考（尤其时序/预测），不是文本 RAG 引擎。
- 没有发现可直接拿来用的“CO₂RR 文献 RAG 引擎”；RAG 核心仍按本功能架构自建，外围用 LangGraph/LangSmith/Ragas/embedding/reranker/MinerU。

## 6. 为什么不是“把问题扔给向量库”

我们的 RAG 需要：范围/版本可追溯、每句可回查页码/原文、无据敢弃答、数值不被 LLM 编造、跨篇比较覆盖每篇、评测隔离真值。通用 RAG 框架/向量库只解决“相似度召回”，不能替代证据模型、citation 绑定、verify、sealed eval；因此：**引擎组件用开源，证据与评测契约自研**。
