# 模块复用/二开总表

日期：2026-12-31  
状态：**最终选型**（选型已定；MinerU、LangGraph、LangSmith、Open Notebook、Flint 等尚未实现）；“当前 v0.1 状态”列如实标注已实现/部分/规划。  
关联：[decisions.md](../decisions.md)、[整体架构](../architecture/overall.md)、[View Artifact 09](../architecture/functional/09-view-artifacts.md)、[RAG 最终方案 10](../architecture/functional/10-rag-pipeline.md)、[最终模块实现表](final-module-implementation.md)、[当前状态与差距](../status.md)。  
图例：**选定** = 最终采用；已实现 / 部分 / 规划 = 当前 v0.1 的实现程度，以 [status.md](../status.md) 为准。

## 0. 复用与自研边界

![功能总览](../architecture/diagrams/functions.png)

```mermaid
flowchart LR
  subgraph REUSE["直接依赖 / 二开（保留归属与许可证）"]
    ON["Open Notebook 前端（MIT）"]
    LG["LangGraph（MIT）+ LangSmith（服务条款）"]
    MU["MinerU（Apache 2.0 + 附加条款）"]
    VS["bge-m3 / FAISS / bge-reranker-v2-m3"]
    FL["microsoft/flint-chart（MIT）"]
    RG["Ragas（Apache-2.0）"]
    TSFM["Chronos 或 TimesFM / Moirai"]
  end
  subgraph CORE["自研核心（不交给开源/外部）"]
    C1["证据链 / trace / verify / 回执"]
    C2["sealed 真值与评测隔离"]
    C3["science_run / observation 与防泄漏"]
    C4["CO2RR 领域规则"]
    C5["View Artifact 契约与 provenance"]
  end
  REUSE -->|作为组件/适配器接入| CORE
```

## 1. 复用/二开总表

| 模块 | 当前 v0.1 状态 | 语料内已有工作（可参考/可复用） | 外部可复用/二开候选 | 建议 / 决定 |
| --- | --- | --- | --- | --- |
| **1. 交互工作台 / NotebookLM UI** | 部分：自研单页（来源/提问/引用/原文跳页/trace/verify/上传） | 无直接 UI；F0555 IM-Chat、F0538 Med.ai ASK 可参考问答流程 | **选定**：[Open Notebook](https://github.com/lfnovo/open-notebook)（MIT；Next.js/React 前端；只二开前端，后端用我们的 FastAPI）；备选 SurfSense（Apache-2.0）、RAGFlow（Apache-2.0）、AnythingLLM（MIT）、Open WebUI（BSD-3） | **二开 Open Notebook**：只 fork 前端 + 我们的 FastAPI；保留 citation/trace/PDF 服务；新增 ArtifactRenderer；不接它的 RAG/向量库/数据库作事实源 |
| **2. 文献解析：正文/SI/表格/图注/OCR** | 部分：Poppler 页文本 + 段落 chunk；无 bbox/表格/图注/OCR | F0329 CO₂RR 文献挖掘/NER（[CO2RR_NER](https://github.com/KIST-CSRC/CO2RR_NER)）；无专门 PDF 版面/表格解析工作 | **选定**：[MinerU](https://github.com/opendatalab/MinerU)（Apache 2.0+附加条款）；备选 PaddleOCR-VL/PP-StructureV3（Apache-2.0）、Docling（MIT）、GROBID | **MinerU 适配器**：主解析正文/SI/表格/图注/OCR；Poppler 保留为基线/回退；独立 Python 3.12 环境/子进程；解析版本化 |
| **3. metadata / Zotero / 文献检索** | 已实现：Zotero 只读 + mapping/screening/results 导入 146 篇；metadata 入 `sources` | F0329 文献挖掘、F0561 ResearchArena（信息收集 benchmark） | Zotero CLI/MCP、pyzotero、Crossref、OpenAlex；旧仓库抓取/映射工具 | 直接用现成库/服务；保持只读、SHA 复核、来源回执；不自研 Zotero 连接器 |
| **4. 存储 / 索引** | 部分：SQLite 单库 + FTS5；原件路径+SHA 不存 BLOB；无 FAISS/dense | 语料不涉及数据库实现 | **选定**：SQLite/FTS5；FAISS（bge-m3 向量）；PostgreSQL 仅在规模化时迁移；sqlite-vec、DuckDB/Parquet 仅参考 | 保留 **SQLite+FTS5**；FAISS 存 bge-m3 向量（可重建）；数据库存结构化/索引/证据，文件系统存原件；向量只作混合检索一支 |
| **5. 证据链 / 寻踪 / 核验** | 部分：sessions/claims/citations/trace/verify 已实现；页/chunk 级锚点；无独立 `evidence_span`/`parse_units`/bbox | 无直接可复用；F0506 CASCADE、F0507 El Agente Gráfico、F0558 SciToolAgent 的 tool trace 可参考 | LangSmith 做执行追踪；无现成替代证据链 | **自研核心**；加 `parse_units`/`evidence_span`/bbox；LangSmith 只做旁路 trace；本地 `receipts`/`verify` 仍是权威 |
| **6. RAG / 检索问答**（拆细见 [10-rag-pipeline](../architecture/functional/10-rag-pipeline.md)） | 部分：FTS5 BM25 + 中英领域别名/缩写 + 证据摘录；DeepSeek 可选；无 dense/rerank/RRF/MMR | F0633 TimeRAF（[代码](https://github.com/hwanyu112/TimeRAF)）、F0615 QuiZSF（检索增强时序，代码待核）、F0631（Chronos/TimesFM/Moirai）、F0555/F0564 等 RAG 用法 | **选定**：LangGraph/LangSmith；bge-m3 + FAISS；bge-reranker-v2-m3；SQLite FTS5；LlamaIndex/LangChain/RAGFlow 仅参考 | **最终方案**：MinerU 结构 chunk + FTS5 BM25 + bge-m3 dense + RRF(k=60) + bge-reranker-v2-m3 + MMR + evidence_span + LangGraph 多跳 + evidence/LLM claims 校验；不做黑盒 RAG；详见 10 号文档 |
| **7. Agent Runtime / 编排 / 工具调度** | 部分：薄 `qa.ask`；无 LangGraph/Dispatcher/检查点 | **F0506 CASCADE**、**F0507 El Agente Gráfico**、**F0531 TeLLAgent**、**F0558 SciToolAgent**（[代码](https://github.com/hicai-zju/scitoolagent)）、**F0564 ChemCrow**（[代码](https://github.com/ur-whitelab/chemcrow-public)）、F0562 Agent Laboratory、F0555 IM-Chat、F0566 GTA（[代码](https://github.com/open-compass/GTA)） | **选定**：[LangGraph](https://github.com/langchain-ai/langgraph)（MIT）；LangSmith；备选 PydanticAI/AutoGen | **LangGraph 编排**：确定性节点 + 工具节点；模型只在 `plan_query`/`synthesize`；checkpoint SQLite（thread_id=session_id）；不用通用 ReAct 自主选择证据 |
| **8. 可观测 / 回执 / 日志** | 部分：`receipts`（source_import/ask）、`retrieval_log`、artifacts 日志；无 `tool_calls`/检查点 | F0507/F0506 执行轨迹可参考 | **选定**：LangSmith（与 LangGraph 配套；毕设可用云端）；备选：自托管 Langfuse、MLflow | **LangSmith 主观测/开发集评测**；本地 receipts/evidence chain 仍权威；回执写 `langsmith_run_id`；不同时上两套观测平台 |
| **9. 评测 / 封存真值 / 人工标注** | 规划：7 个单测 + 手工 verify；无冻结评测集/真值/标注 | F0606 TFRBench、F0656 TSFM-Bench（[代码](https://github.com/decisionintelligence/TSFM-Bench)）、F0585 FETS（[代码](https://github.com/OberMarco/Energy_Benchmark_TSFM_pub)）、F0561 ResearchArena、F0566 GTA、F0563 materials benchmark | **选定**：LangSmith（dev experiments）+ Ragas（Apache-2.0）；本地 `evals/sealed` + 本地 runner；MLflow 可选 | LangSmith 跑开发集/看板 + Ragas；**封存真值/人工标注本地隔离**，不上传运行时可见数据集；30–50 条冻结问题；sealed test 只评不调参 |
| **10. 数值 / 时序预测** | 规划：本仓库未实现；本机 Weseler/PiperION 作者 TXT 可导入（只读，尚未入库） | **基础模型/评测**：F0631/F0590/F0598/F0662/F0648/F0614/F0616/F0602/F0585/F0656；**适配**：F0652 AdaPTS（[代码](https://github.com/abenechehab/AdaPTS)）、F0650 TFMAdapter（[代码](https://github.com/AfrinDange/tfmadapter)）、F0612 TS-Memory（[代码](https://github.com/sisuolv/TS-Memory)）、F0604 ChaTSFM（[代码](https://github.com/Clearloveyuan/ChaTSFM)）、F0633 TimeRAF、F0613 MEMTS（[代码](https://github.com/ecnuabmlab/MEMTS)）；**RUL/退化（仅方法参考）**：F0664 RUL、F0588 电池退化；**零样本**：F0680 LLMTime、F0681 ForecastPFN、F0671 LSTPrompt；**领域**：F0184 EIS 预警、F0110 阻抗退化、F0030 DRT、F0364 SOEC 预测（无代码） | **选定**：[Chronos](https://github.com/amazon-science/chronos-forecasting)、[TimesFM](https://github.com/google-research/timesfm)、[Moirai/uni2ts](https://github.com/SalesforceAIResearch/uni2ts)；scikit-learn/statsmodels/Darts/sktime；适配器备选 AdaPTS 或 TFMAdapter（必要时选 1 个） | **自研 run store + baselines**（persistence/early mean/trend）；选 **1 个基础模型**零样本（Chronos 或 TimesFM/Moirai）；必要时 **1 个适配器**（AdaPTS 或 TFMAdapter）；电池/RUL 仅作方法参考、不直接迁移；**无 CO₂RR 预训练模型** |
| **11. 运行 / 观测数据入库（原值/规范值/缺失/as-of）** | 规划：未实现 | F0184 在线 EIS 早期预警、F0110 阻抗分析、F0030 DRT/加速应力、F0364 SOEC 长期预测、F0588/F0664（数据/代码，仅方法参考）；均非 CO₂RR run store | 无现成模块；数据来自 Weseler/Zenodo/Figshare/附件；旧仓库 run_store 研究可参考；Parquet 仅参考 | **自研核心**；Weseler/PiperION 作者 TXT 可导入（只读）；原值/缺失/单位/as-of/delay/评分/回执；数值计算不交给 LLM |
| **12. View Artifact（交互式输出）** | 规划：无 `output_artifacts`；只有日志/报告/截图 | 无直接；F0588/F0664 代码的绘图/评测可参考 | **选定**：[flint-chart](https://github.com/microsoft/flint-chart)（MIT；52 图/5 后端/14 主题/23 交互；React `<FlintChart>`）；表格/表单用 React 表格 + JSON Schema；备选 ECharts/Vega-Lite 原生 spec | **View Artifact**（chart/table/form/timeline/evidence）；chart 用 **Flint**；`data` 由确定性工具产出，LLM 只写 chart_spec/注释；provenance/data_hash/flint_version；as-of/筛选回调后端；导出 PNG/SVG/CSV + provenance |
| **13. 表格 / 图数字化 / 导出** | 部分：artifacts 有报告/日志/截图；无图表生成/正式导出/数字化 | F0184/F0110/F0030 的 EIS/DRT 图；F0329 文献挖掘可视化；无代码 | Flint（曲线/图渲染）、WebPlotDigitizer 类工具（曲线数字化）、MinerU（表格）、CSV/SVG 导出 | **数字化单独 artifact**（digitized_table/digitized_curve：原图/校准/点/误差/审核）；MinerU 出表、WebPlotDigitizer 类工具取曲线；人工确认；不把数字化点当原始观测；导出带 provenance |

## 2. 已选技术栈（一句话）

Open Notebook 二开 UI（只做 UI，保留我们的 citation/trace/PDF 服务）→ 我们的 FastAPI 后端 → LangGraph Runtime → 确定性工具/证据库；MinerU 解析；LangSmith 追踪与开发集评测 + Ragas；本地 sealed 真值评测；View Artifact 用 Flint 渲染；SQLite + FTS5 + FAISS + 文件系统混合存储；DeepSeek 仅 query planning/synthesis。

## 3. 必须自研的核心（不交给开源/外部）

1. **证据链/寻踪**：source→artifact→parse_units→evidence_span→citation→trace/verify/回执。
2. **封存真值与评测隔离**：`evals/sealed`、本地 runner、防测试泄漏、科学指标。
3. **数值运行库与防泄漏**：`science_run/observation`、原值/缺失/单位/as-of/delay/预测-评分分离。
4. **CO₂RR 领域规则**：术语/单位/表头/低文本/OCR 可信上限、“未命中≠不存在”。
5. **View Artifact 数据契约与 provenance**：确定性数据、哈希/版本、交互重算、人工核验。

## 4. 语料内“有代码、可优先看”的清单

- 时序基础模型/评测：F0631（Chronos/TimesFM/Moirai）、F0590（Chronos-2）、F0598/F0662（多模型对比）、F0656 TSFM-Bench、F0585 FETS。
- 时序适配/退化：TimeRAF（F0633）、MEMTS（F0613）、AdaPTS（F0652）、TFMAdapter（F0650）、TS-Memory（F0612）、ChaTSFM（F0604）；TSFM-Battery（F0588，电池退化）与 RUL（F0664，航空 RUL）仅作方法参考，不直接迁移为 CO₂RR 结论。
- 科研 Agent/工具：CASCADE（F0506）、El Agente Gráfico（F0507）、SciToolAgent（F0558）、ChemCrow（F0564）、GTA（F0566）、ResearchArena（F0561）、Agent Laboratory（F0562）。
- 文献处理：CO2RR_NER（F0329）。
- CO₂RR 领域预测/预警：F0184、F0110、F0030、F0364——**未发现公开代码，不能直接当模块**，作为特征/评价设计参考。

## 5. 当前状态（v0.1）

当前只有文献证据闭环：146 篇 Zotero 已核验正文导入、SQLite + FTS5/BM25、中英别名、证据摘录（离线）/可选 DeepSeek 归纳与回退、trace/verify、CLI 与临时单页 Web、7 个单测通过。表中“已实现/部分”对应这些能力；Open Notebook UI、FastAPI、LangGraph、LangSmith、MinerU、bge-m3/FAISS/reranker、数值/时序、View Artifact/Flint、sealed 评测均为目标，尚未实现。逐项差距见 [status.md](../status.md)。
