# 当前实现状态与目标差距

日期：2026-12-31  
当前代码：v0.1（文献证据闭环）；最终目标：见 [architecture/overall.md](architecture/overall.md) 与 [implementation/final-module-implementation.md](implementation/final-module-implementation.md)。

## 1. 当前 v0.1 已实现（真实证据）

| 项 | 证据 |
| --- | --- |
| 语料 | 146 篇 Zotero 已核验正文；SHA-256 146/146 与 `results.jsonl` 一致；594.6 MB；metadata：标题/作者/年份/期刊 146，DOI 125，摘要 144 |
| 解析 | Poppler 页文本；3,035 页；13,398 chunks；135 ok + 11 partial（低文本页标记）；0 failed |
| 检索 | SQLite FTS5/BM25；scope all/core/topic/method/background/source；中英别名/缩写；确定性重排 |
| 问答 | 离线证据摘录（默认）；可选 DeepSeek 归纳（claims/evidence_ids 校验、失败回退）；abstain |
| 证据链 | `sources/artifacts/parse_versions/pages/chunks/sessions/claims/citations/retrieval_log/receipts`；trace/verify（重算 SHA + 重读/重抽页） |
| 入口 | CLI（init/import-zotero/add/status/list/ask/trace/verify/serve）；临时单页 Web（来源/提问/引用/PDF 跳页/trace/verify/上传） |
| 测试 | 7 个单元测试通过（导入/解析/检索/范围/引用/篡改检测/LLM 伪造引用回退） |

## 2. 最终目标中尚未实现

| 模块 | 现状 | 目标 |
| --- | --- | --- |
| Open Notebook UI | 临时自研单页 | 二开 Open Notebook 前端；保留 citation/trace/PDF；ArtifactRenderer |
| FastAPI 后端 | 标准库 HTTP server | FastAPI/Pydantic/OpenAPI；Open Notebook 接口；`/api/artifacts`、`/api/review` |
| LangGraph Runtime | 薄 `qa.ask` | LangGraph 节点/状态/预算/检查点/人工中断；LangSmith trace |
| MinerU 解析 | Poppler 页文本 | MinerU `parse_units`（表格/图注/公式/bbox/OCR）+ Poppler 回退 |
| 数据 v2 | 11 表+FTS5 | 增 `artifact_source/parse_units/evidence_span/chunk_embeddings/science_*/output_artifacts/tool_calls/human_reviews` 与 artifact 字段 |
| 混合 RAG | FTS5 + 别名 + 确定性重排 | + bge-m3/FAISS dense、RRF(k=60)、bge-reranker-v2-m3、MMR、多篇覆盖、evidence_span |
| 数值/时序 | 未实现 | run store + 基线 + Chronos/TimesFM/Moirai + View Artifact |
| View Artifact | 未实现 | output_artifacts + Flint chart + table/form/timeline/evidence/digitized + 导出/provenance |
| 评测 | 7 单测 + 手工 verify | LangSmith dev experiments + Ragas + 自定义 evaluator + 本地 sealed test |
| SI/源表 | 未导入 | artifact role=si/source_data/figure；MinerU/表格解析；来源/版本/许可 |
| 安全/隔离 | 部分（本地、只读、SHA） | sealed truth 隔离、LangSmith run id、人工复核、完整审计 |

## 3. 当前保留为最终方案基础的部分

- 146 篇语料 + Zotero 只读/台账/SHA 校验；
- SQLite + FTS5（作为混合检索的 sparse 分支）；
- 证据摘录/claims/citations/receipts/trace/verify；
- 中英领域别名、数值/时长 proximity、跳过参考文献/清理连字等规则；
- CLI/测试/回读原件逻辑。

## 4. 最终验收（目标态）

1. Open Notebook UI → FastAPI → LangGraph 的文献问答全链路；引用卡片、页码、PDF 跳页、trace/verify 可用。
2. MinerU 解析 SI/表格/图注/bbox；`parse_units/evidence_span` 可回查；Poppler 回退。
3. 混合 RAG 在 30–50 条 dev 集上给出对比：BM25 vs hybrid/rerank 的 Recall@k、citation support、abstain、verify、延迟。
4. 数值：Weseler/PiperION 导入 run store；baselines + 1 个基础模型；as-of/delay 防泄漏；View Artifact 可交互/可导出。
5. LangSmith dev experiments + Ragas；最终测试本地 sealed；无测试泄漏/调参。
6. 无整篇 PDF 给模型/LangSmith；Zotero 只读；事实源/派生/观测边界清楚。

## 5. 已知风险/待定项

- Open Notebook 只 fork 前端还是合并后端 FastAPI（当前方案：只 fork 前端，保留我们的 FastAPI）；需集成 spike。
- LangSmith 云端（毕设推荐）vs 自托管 Langfuse（若数据不能出域）；不同时上两套。
- MinerU CPU/Windows/独立 Python 3.12 环境与耗时；先验证 SI/表格样本。
- bge-m3/reranker CPU 延迟；索引可重建；开发集确定是否启用。
- Flint 的科学图表覆盖（多序列 FE/Nyquist/误差棒）PoC；不支持的类型回退 ECharts/Vega-Lite 原生 spec。
- 领域数据/标签不足：暂无 CO₂RR 预训练时序模型；run store 先于 RUL/失稳风险。
