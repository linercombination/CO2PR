# 验收与风险

日期：2026-12-31  
定位：本文件给出最终方案的验收条件与已知风险，用于指导开发、评审与交付；不记录开发进度。阶段实施顺序、人工门与进度 checkbox 见 [阶段验收](phased-acceptance.md)。  
关联：[整体架构](architecture/overall.md)、[最终模块实现表](implementation/final-module-implementation.md)、[模块复用/二开总表](implementation/module-reuse-matrix.md)、[阶段验收](phased-acceptance.md)、[决策记录](decisions.md)、[README](../README.md)。

## 1. 验收条件（最终目标）

1. **交互与后端**：Open Notebook 二开 UI → FastAPI → LangGraph 的文献问答全链路可用；引用卡片、页码、PDF 跳页、trace/verify、ArtifactRenderer 可用；Open Notebook 不接管 RAG/事实源。
2. **解析与证据**：MinerU 产出 `parse_units` 与 `evidence_span`；SI/表格/图注/公式/bbox/OCR 可回查；Poppler 回退可用；重解析只新增版本，旧引用仍可解析。
3. **混合 RAG**：30–50 条冻结问题上的开发集对照覆盖 BM25 vs hybrid/rerank 的 Recall@k、citation support、abstain、verify 与延迟；无效引用丢弃、无有效证据回退/abstain；不把未命中当不存在。
4. **数值/时序**：Weseler/PiperION 数据经 `run.ingest` 进入 run store；基线与 1 个零样本基础模型可对照；as-of/delay 可见性与防泄漏检查通过；预测/比较结果生成可交互、可导出的 View Artifact；显式评分可复算。
5. **观测/评测**：LangSmith 保存开发集 trace/experiments；Ragas 与自定义 evaluator 输出完整指标与失败清单；最终测试在本地 `evals/sealed` 只评一次、不调参；sealed 真值运行时不可读。
6. **数据与安全边界**：SQLite v2（22 表，含 FTS5 虚表）+ FAISS + 文件系统原件 + 独立 checkpoint + 独立 sealed 落地；原件只读、Zotero 只读、SHA 可复核；不存 PDF BLOB；不把整篇 PDF/真值外发模型或 LangSmith；事实源/派生/非事实源边界清楚。
7. **工具与回执**：所有功能经统一工具契约访问数据；每次调用写 `tool_calls` 与回执；工具版本/模型版本/参数/输入结果哈希可回查；`verify` 按维度分级报告；人工复核写 `human_reviews`。
8. **测试与复现**：契约/失败路径/幂等/篡改检测/隔离/端到端测试通过；数据版本、配置、模型/提示版本、种子与回执可复现；文档与实现一致。

> 验收分层：上述条件 1–8 是**最终口径**。首期 NotebookLM 文献证据问答的交付验收见 [阶段验收](phased-acceptance.md) P6，只覆盖首期文献范围；P8 才按本节条件 1–8 完成全系统最终验收。首期不建数值表、不交付数值/时序与 View Artifact。
>
> 条件 6 的“22 表”是当前 08 的 v2 目标；首期只建 18 张文献/共享表。P7 按 run+series 冻结数值数据契约时，会同步修订表数、主键与条件 6 的表述（已暂定新增 `science_series`）；在此之前不以 22 表作为首期验收要求。

## 2. 已知风险与待定项

- **Open Notebook 集成**：只 fork 前端、保留我们的 FastAPI；需先做集成 spike（来源→提问→引用→PDF→trace/verify）。若前端与自带 API 耦合过深，评估最小改造范围，不让其接管事实源。
- **LangSmith 数据边界**：毕设可用云端，只发问题、必要证据片段与开发集数据；若数据不能出域，则整体切换为自托管 Langfuse/自托管部署；不同时上两套观测平台。
- **MinerU 环境与耗时**：CPU/Windows 适配、独立 Python 3.12 环境与解析耗时需实测；先用 SI/表格样本对比 Poppler；大表格/扫描页需检查 OCR 与覆盖率。
- **bge-m3 / reranker 延迟**：CPU 推理延迟与内存需实测；索引可重建；融合权重、是否启用 dense/rerank 以开发集指标与预算决定，不用测试集调参。
- **Flint 科学图表覆盖**：多序列 FE、EIS Nyquist、误差棒/区间等图需 PoC；个别不支持类型回退 ECharts/Vega-Lite 原生 spec；数据必须来自确定性工具。
- **数据与标签**：CO₂RR 无公开预训练时序模型；运行数量、单位/事件/删失标签有限；RUL/失稳风险以 run store 与足够标签为前提；电池/RUL 结果不直接迁移。
- **评测过拟合与泄漏**：30–50 条冻结问题必须按论文/主题划分 dev 与 sealed；sealed 仅本地 runner 可读；LLM-as-judge 仅辅助；报告含分母与失败清单。
- **单机 SQLite 假设**：面向单机受控环境；规模化时结构化迁 PostgreSQL、大文件迁对象存储、FAISS 可换 HNSW；sealed 隔离与回执语义保持不变。

## 3. 交付检查

- 文档：相对链接检查 0 坏链；图与正文一致；术语/表名/字段/接口在各文档一致；阶段划分、人工门与进度只在 [阶段验收](phased-acceptance.md) 维护。
- 接口：正式接口与 [API 契约](api-contract.md)/OpenAPI 一致；每个接口附使用案例；旧别名只出现在迁移表并有弃用计划。
- 阶段：P0–P8 验收记录齐全；首期 P0–P6 与最终 P8 分别验收（P6 首期交付验收不替代 P8 全系统最终验收）；强制人工门已签字；[阶段验收](phased-acceptance.md) 第 3 节 checkbox 与验收记录一致；未通过或未闭环阶段未放行。
- 数据：迁移/备份/回滚与一致性校验可执行；原件 SHA 复核通过；FTS/FAISS 重建可验证。
- 测试：单元、契约、失败路径、隔离、端到端与评测隔离测试全部通过；原始文件、Zotero 与 sealed 不被修改。
- 论文/答辩材料：模块—方法—评测对应清楚；开源依赖与归属明确；限制与失败案例如实呈现。
