# 后续扩展与非目标

日期：2026-12-31  
定位：已定最终范围全部在最终架构内（不分期）；本文件只记录**非目标**与**可选扩展**及其触发条件，不改变已定方案与验收口径。  
关联：[status.md](status.md)、[decisions.md](decisions.md)（D-009）、[overall.md](architecture/overall.md)、[final-module-implementation.md](implementation/final-module-implementation.md)、[07 独立评测](architecture/functional/07-evaluation.md)、[sources.md](sources.md)。

## 1. 定位

最终目标方案已经完整覆盖：Open Notebook 二开 UI、FastAPI、LangGraph Runtime、MinerU 解析与 `parse_units`、混合 RAG（BM25 + bge-m3/FAISS + RRF + reranker + MMR + `evidence_span`）、数值/时序（run store + 基线 + 零样本 TSFM）、View Artifact（Flint）、LangSmith + Ragas 观测/开发集评测、本地 sealed 最终测试。本文不重复这些内容，只回答两个问题：**哪些事明确不做**、**哪些扩展可做但要在什么条件下做**。

![功能总览与范围](architecture/diagrams/functions.png)

```mermaid
flowchart TB
  subgraph IN["最终范围内（已定最终方案）"]
    A["Open Notebook 二开 UI + FastAPI"]
    B["LangGraph Runtime：预算 / 检查点 / 人工中断"]
    C["MinerU + parse_units + 混合 RAG + evidence_span"]
    D["run store + 基线 + 零样本 TSFM + View Artifact"]
    E["LangSmith + Ragas + 本地 sealed 评测"]
  end
  subgraph OUT["非目标（当前不做）"]
    X1["通用 ReAct 自主 agent"]
    X2["CO2RR 预训练模型 / RUL / 失稳风险"]
    X3["多用户 / 公开部署 / 多租户"]
    X4["自动写 Zotero / 整篇 PDF 外发 / LLM 算数"]
    X5["测试集调参 / 纯向量 RAG / 黑盒 RAG 当核心"]
  end
  subgraph OPT["可选扩展（触发条件驱动）"]
    O1["更多 SI / 源表 / 图"]
    O2["曲线数字化 digitized_*"]
    O3["中文 LLM 回答"]
    O4["TSFM 适配器 / 更多对照"]
    O5["自托管 Langfuse 备选"]
    O6["论文写作辅助 / 更多领域数据"]
  end
  IN -.->|触发条件满足后评估| OPT
  OUT -.->|边界约束| IN
```

## 2. 非目标

| 非目标 | 原因与边界 |
| --- | --- |
| 通用 ReAct 自主 agent | 检索、工具与循环由 LangGraph 显式节点、预算与停止条件控制；不让 LLM 自由决定下一步或选证据；避免不可审计的循环与不可复现的成本。 |
| CO₂RR 预训练时序模型 | 无公开的 CO₂RR 预训练时序模型，现有运行数据规模也不足；数值路线固定为统计基线（persistence/early mean/trend）+ 零样本 TSFM（Chronos 或 TimesFM/Moirai 之一）；不做预训练/微调大模型。 |
| RUL / 失稳风险预测 | 缺少统一的失效事件定义与足够标签，数据中断、计划结束、运行时长都不能当失效；F0588 电池退化、F0664 航空 RUL 有代码但不可直接迁移为 CO₂RR 结论。进入需先有失效事件定义、足够标签与外部验证，当前不满足。 |
| 多用户 / 公开部署 / 多租户 | 毕设按单机、本地受控运行；公开部署、多租户隔离与运维不在最终范围；当前原型不暴露公网。如确需多人/远程访问，仅按“认证与项目隔离”可选扩展评估。 |
| 自动写 Zotero | Zotero 只读（`immutable=1`），不直接写 `zotero.sqlite`；高亮/笔记/标签写回不在当前范围，如需写回只经 Zotero CLI/MCP 且人工确认（见可选扩展）。 |
| 整篇 PDF/SI 外发模型或 LangSmith | 只发送问题与限定证据窗口（6–8 条/约 4–6k tokens）；LangSmith 只做 trace/开发集，不放整篇 PDF、sealed 真值或人工标注。 |
| LLM 算数 / 画数据 / 选证据 | 数值、趋势、比较、评分由 `run.query/forecast/compare` 等确定性工具完成；图表 `data` 来自工具，LLM 只写 `chart_spec`/注释；证据由混合检索与重排产生，LLM 只在给定 evidence 上归纳。 |
| 用测试集调参 | 30–50 条冻结问题按开发/测试隔离；LangSmith 只做开发集实验；最终测试在本地 `evals/sealed` 只评不调参，修改测试集需新版本并记录原因。 |
| 纯向量 RAG / 黑盒 RAG 框架当核心 | 需要 BM25 的精确术语/数字/缩写能力、bge-m3 的语义/跨语言能力，以及可回查的 `evidence_span`/回执；向量只是混合检索的一支；LlamaIndex/LangChain/RAGFlow 等只作参考。 |
| 原始文献编辑 / 通用 PDF 阅读器 | 原件只读；UI 只做 citation、页码、PDF 跳页、trace/verify 与 Artifact 展示；不做批注编辑、OCR 修图或文献管理器替代品。 |
| 数字化曲线当原始观测 | `digitized_table/digitized_curve` 是单独 artifact 类型，必须保留原图区域、校准、误差与人工确认；不写入 `science_observation`，不冒充作者原表。 |
| 外部知识问答 / 无据综述 | 只基于给定证据回答；无有效证据只能 `unsupported`/abstain；不引用外部知识、不把单次实验普适化、不把未命中当“文献没有”。 |

## 3. 可选扩展（触发条件与边界）

| 扩展 | 触发条件 | 边界 |
| --- | --- | --- |
| 更多 SI / 源表 / 图入库 | 论文问题需要表格/源表数值或图注证据，且来源、许可、版本可核 | 以 `role=si/source_data/figure` 单独登记与解析；可独立过滤；不混入正文索引冒充作者报告值；SI 不继承正文许可。 |
| 曲线数字化（`digitized_table` / `digitized_curve`） | 只有图、无原始表，且人工可完成坐标校准与确认 | 单独 artifact + 原图区域/校准/点/误差/审核；人工确认后才可用；不作原始观测，不自动进入 run store。 |
| 回答可读性增强（中文长综述/多段写作） | 开发集显示默认归纳的可读性不足，且 citation support/abstain 指标不下降 | 最终方案已要求按问题语言回答；增强只改表达与结构，不改证据/引用/弃答约束；`evidence` 仍为默认；claims/`evidence_id` 约束、无效丢弃/回退/abstain 不变；不引用外部知识；LLM 失败回退。 |
| 时序适配器（AdaPTS 或 TFMAdapter，只选 1 个） | 零样本基线在开发集稳定优于 persistence/early mean/trend，且运行数量与标签足够 | 只选 1 个适配器；按运行/论文分组防泄漏；记录模型/参数/种子；不预训练 CO₂RR 模型；测试集只评不调参。 |
| 更多 TSFM 对照（Chronos / TimesFM / Moirai 组合） | 开发集显示需要多模型对照，且 CPU/时间成本可承受 | 只做零样本对照与显式评分；版本/参数入回执；不预设优于基线；不读未来行/真值。 |
| 自托管 Langfuse 备选 | 数据不能出域，或 LangSmith 云端不可用/不满足数据边界 | 替代 LangSmith 做观测与开发集；不同时上两套观测平台；本地 `receipts`/evidence chain 仍是权威；需要重新配置 trace 与权限。 |
| 论文写作辅助（章节草稿/图表说明） | 证据链、评测与人工复核流程稳定，且输出只引用已核验 claims/citations | 只基于本地证据与回执；不生成无据结论；引用可回查；人工复核；不替代引用与 sealed 评测，不自动写 Zotero。 |
| 更多领域运行数据 / 跨研究留出 | 获得可比作者原表、工况与单位信息，且可比性可论证 | 不合并不同工况/不同实验曲线；跨研究比较单独报告；不把电池/航空 RUL 结论迁移为 CO₂RR 结论。 |
| 认证与项目隔离 | 确需多人或远程访问时（当前不做） | 增加 FastAPI 认证、限流、项目隔离与安全审计；仍保持单事实源与 sealed 隔离；公开部署/多租户不在范围。 |
| 规模化存储（PostgreSQL / 对象存储 / HNSW） | 语料、并发或多项目增长到 SQLite、单机文件系统或 Flat 索引不足时 | 结构化记录迁 PostgreSQL、大文件迁对象存储、FAISS 可换 HNSW；保持“一份事实源”；sealed 隔离与回执语义不变。 |
| Zotero 写回（标签/笔记） | 需要把结论或复核结果回写 Zotero 时 | 仅经 Zotero CLI/MCP，不直接写 `zotero.sqlite`；记录回执与操作者；默认关闭，人工确认。 |
| 更多 Flint 图表/主题二开 | Flint PoC 发现多序列 FE、Nyquist、误差棒等科学图覆盖或主题不足 | 优先 Flint 薄包装/主题/模板二开（MIT，保留归属）；个别不支持类型回退 ECharts/Vega-Lite 原生 spec；不整体换框架，不改“数据来自确定性工具”。 |
| 中文/多语言检索与别名扩展 | 开发集显示非领域中文词、同义表达或跨语言召回不足 | 扩充领域别名/缩写表与 query planning；记录规则版本；只用开发集评估，不用测试集调参。 |

## 4. 当前状态（v0.1）

当前 v0.1 只实现文献证据闭环（146 篇导入、SQLite+FTS5、证据摘录/可选 DeepSeek、trace/verify、CLI/单页 Web、7 个单测）；上表“最终范围内”的其余部分均为目标，尚未实现。可选扩展均未开始。实现与差距以 [status.md](status.md) 为准。

## 5. 关联

- [status.md](status.md)：当前实现、差距、验收与风险；
- [decisions.md](decisions.md)：D-009 非目标与架构边界，D-012 最终技术栈；
- [architecture/overall.md](architecture/overall.md)：最终整体架构；
- [implementation/final-module-implementation.md](implementation/final-module-implementation.md)：S01–S13 / R01–R16 最终实现；
- [sources.md](sources.md)：语料、SI/作者数据与使用边界。
