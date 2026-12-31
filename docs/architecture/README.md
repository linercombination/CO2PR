# 架构文档索引

日期：2026-12-31  
本目录描述**最终目标架构**（终态设计），作为整个开发过程的指导与验收依据；**架构本身不含实施优先级**。交付优先级为：首期先完成 NotebookLM 类文献证据问答（P0–P6），时序预测与数值扩展后置（P7–P8）；终态架构、后置模块与最终验收条件不因排序裁剪。最终验收条件与风险见 [../acceptance.md](../acceptance.md)，阶段实施、人工门与进度 checkbox 见 [../phased-acceptance.md](../phased-acceptance.md)，HTTP v1 接口与每个接口的使用案例见 [../api-contract.md](../api-contract.md)。

## 1. 文档结构

| 类别 | 内容 | 文档 |
| --- | --- | --- |
| 整体架构 | Agent 分层、入口/UI、Runtime、功能、工具、数据、输出、评测、边界 | [overall.md](overall.md) |
| 功能架构 | 每个功能/子系统的职责、实现、数据/接口 | `functional/01–10` |
| 架构图 | 整体、模块总览、交互、文献、Runtime、共用工具、数值、寻踪、评测、Artifact、数据、RAG（2 总览 + 10 模块） | `diagrams/*.png`；源 [co2pr-architecture.drawio](diagrams/co2pr-architecture.drawio) |
| 最终实现表 | 系统 S01–S13 + RAG R01–R16 的最终组件/参数/接口 | [../implementation/final-module-implementation.md](../implementation/final-module-implementation.md) |
| 复用/二开总表 | 各模块自研/复用/二开与语料/外部候选 | [../implementation/module-reuse-matrix.md](../implementation/module-reuse-matrix.md) |
| 验收与风险 | 最终验收条件、风险与交付检查 | [../acceptance.md](../acceptance.md) |
| 阶段验收 | P0–P8：首期 NotebookLM（P0–P6）与后置时序（P7–P8）的实施顺序、自动化验收、强制人工门与进度 checkbox | [../phased-acceptance.md](../phased-acceptance.md) |
| 接口契约 | HTTP v1 路径、鉴权、错误、使用案例与迁移 | [../api-contract.md](../api-contract.md) |
| 决策 | 选型与关键决定（D-001…D-014） | [../decisions.md](../decisions.md) |

## 2. 最终技术栈

**Open Notebook 二开 UI**（保留 citation/trace/PDF 服务）→ 我们的 **FastAPI** → **LangGraph Runtime** → 确定性工具/证据库；**MinerU** 解析；**FTS5 + bge-m3/FAISS + RRF + bge-reranker-v2-m3** 混合 RAG；**LangSmith + Ragas** 观测/开发集评测 + 本地 **sealed** 真值；**View Artifact** 用 **Flint** 渲染；**SQLite/FTS5/FAISS + 文件系统** 混合存储；**DeepSeek** 仅 query planning/synthesis。

## 3. 功能架构文档

| # | 文档 | 对应节点 | 核心内容 |
| --- | --- | --- | --- |
| 01 | [交互与工作台](functional/01-interaction-workspace.md) | A、D | Open Notebook 二开、FastAPI 接口、引用/PDF/trace/Artifact 交互 |
| 02 | [文献解析、存储与证据](functional/02-literature-evidence.md) | A→B→C（文献）、J | Zotero/SI/源表导入、MinerU/parse_units、artifact/角色/来源、evidence_span、trace/verify |
| 03 | [单一 Runtime 与会话](functional/03-runtime-session.md) | E | LangGraph 节点/状态/预算/检查点、工具调度、模型网关、LangSmith trace |
| 04 | [共用的本地工具](functional/04-shared-tools.md) | I | 工具契约、目录、allowlist、错误/回执；source/evidence/run/forecast/compare/artifact/provenance |
| 05 | [数值分析：趋势预测与条件比较](functional/05-numeric-analysis.md) | F、G、C（运行） | run/observation 库、基线、Chronos/TimesFM/Moirai、adapter、as-of/delay、评分、View Artifact |
| 06 | [寻踪、回执与核验](functional/06-provenance-receipts.md) | J | 证据链、ID/版本、回执、verify、LangSmith run id、人工复核、失败语义 |
| 07 | [独立评测与封存真值](functional/07-evaluation.md) | K、L | LangSmith dev experiments、Ragas、自定义 evaluator、本地 sealed truth、协议/指标/防泄漏 |
| 08 | [数据与契约](functional/08-data-and-contracts.md) | C（全量） | 目标 schema（文献/解析/证据/运行/会话/工件/回执、首期 18 表与 P7 数值扩展）、FAISS/文件系统/checkpoint/sealed 边界 |
| 09 | [View Artifact](functional/09-view-artifacts.md) | J、前端 | 输出工件 JSON、Flint 图表、表格/表单/时间线/证据卡、交互重算、导出/数字化 |
| 10 | [RAG / 检索问答（最终方案）](functional/10-rag-pipeline.md) | H、I、C | 16 个子模块：结构 chunk、过滤、query planning、BM25+dense、RRF、rerank、MMR、上下文、生成、引用、失败、多跳、表格/SI/numeric、评测 |

## 4. 用户流程 A–L 对照（最终）

```text
A 上传/Zotero 导入 正文、SI、源表
  → B 原件/SHA、来源、MinerU 版本化解析（parse_units）
  → C SQLite 文献/解析/证据/运行/工件 + FAISS 向量
D Open Notebook UI → FastAPI → E LangGraph Runtime/会话（checkpoint、预算、人工中断）
  → F 趋势预测 / G 条件比较 / H 文献问答 → I 共用本地工具
  → J 结果/图表/View Artifact/回执/出处 → K 独立评测 ← L 封存真值/人工标注
```

| 节点 | 功能文档 | 最终实现 |
| --- | --- | --- |
| A 输入 | 01、02 | Zotero 只读 + SI/源表 artifact；上传副本 |
| B 解析 | 02 | MinerU parse_units（表格/图注/公式/bbox/OCR）；Poppler 回退 |
| C 数据 | 02、05、08 | SQLite v2 + FTS5 + FAISS + 文件系统 + checkpoint + sealed |
| D 入口 | 01 | Open Notebook fork + FastAPI（保留 citation/trace/PDF） |
| E Runtime | 03 | LangGraph 节点/状态/检查点/工具调度/LangSmith |
| F/G 数值 | 05 | run store + 基线 + Chronos/TimesFM/Moirai + View Artifact |
| H 文献问答 | 02、10 | 混合 RAG（FTS5+bge-m3+RRF+rerank）+ evidence/LLM claims + citation |
| I 工具 | 04 | 确定性工具/allowlist/契约/回执 |
| J 出处/工件 | 06、09 | evidence chain/verify/receipt + View Artifact/Flint + 导出 |
| K/L 评测 | 07 | LangSmith dev + Ragas + 本地 sealed + 人工标注 |

## 5. 架构图

12 张图 = 2 张总览（整体架构、模块总览）+ 10 张模块实现图（M01–M10）。每张图只保留结构、节点与主干关系，字段、参数、错误枚举和验收细节写在对应文档正文；图下附“图解读”。

| 页 | 图 | 文件 | 用于 |
| --- | --- | --- | --- |
| 01 | 整体架构 | [diagrams/overall.png](diagrams/overall.png) | [overall.md](overall.md) / README |
| 02 | 模块总览 | [diagrams/functions.png](diagrams/functions.png) | overall / 本索引 / roadmap / 复用矩阵 |
| 03 | M01 交互与工作台 | [diagrams/interaction.png](diagrams/interaction.png) | [01](functional/01-interaction-workspace.md) |
| 04 | M02 文献解析与证据 | [diagrams/literature-evidence.png](diagrams/literature-evidence.png) | [02](functional/02-literature-evidence.md) / sources |
| 05 | M03 Runtime 与会话 | [diagrams/runtime.png](diagrams/runtime.png) | [03](functional/03-runtime-session.md) |
| 06 | M04 共用工具 | [diagrams/tools.png](diagrams/tools.png) | [04](functional/04-shared-tools.md) |
| 07 | M05 数值与时序 | [diagrams/numeric.png](diagrams/numeric.png) | [05](functional/05-numeric-analysis.md) |
| 08 | M06 寻踪与核验 | [diagrams/provenance.png](diagrams/provenance.png) | [06](functional/06-provenance-receipts.md) |
| 09 | M07 独立评测 | [diagrams/evaluation.png](diagrams/evaluation.png) | [07](functional/07-evaluation.md) |
| 10 | M08 数据与存储 | [diagrams/data.png](diagrams/data.png) | [08](functional/08-data-and-contracts.md) / data README |
| 11 | M09 View Artifact | [diagrams/artifacts.png](diagrams/artifacts.png) | [09](functional/09-view-artifacts.md) / artifacts README |
| 12 | M10 RAG 检索 | [diagrams/rag.png](diagrams/rag.png) | [10](functional/10-rag-pipeline.md) |

- **可编辑源**：[co2pr-architecture.drawio](diagrams/co2pr-architecture.drawio)（Next AI Draw.io，多页）。改图在源文件中进行，再按页导出同名 PNG。
- **文本版**：正文保留 Mermaid；图与 Mermaid 描述同一结构，细节以正文为准。
- **图解读**：每张图下用 2–4 句说明主流程与关键边界；不把字段、参数、错误码堆进图里。

## 6. 阅读顺序

1. [overall.md](overall.md) + `overall.png` + `functions.png`；
2. [10-rag-pipeline.md](functional/10-rag-pipeline.md) + `rag.png`（RAG 最终方案）；
3. [03-runtime-session.md](functional/03-runtime-session.md) + `runtime.png`（LangGraph）；
4. [02-literature-evidence.md](functional/02-literature-evidence.md) + `literature-evidence.png`；
5. [09-view-artifacts.md](functional/09-view-artifacts.md) + `artifacts.png`；[05-numeric-analysis.md](functional/05-numeric-analysis.md) + `numeric.png`；
6. [07-evaluation.md](functional/07-evaluation.md) + `evaluation.png`；[08-data-and-contracts.md](functional/08-data-and-contracts.md) + `data.png`；
7. [04-shared-tools.md](functional/04-shared-tools.md) + `tools.png`；[06-provenance-receipts.md](functional/06-provenance-receipts.md) + `provenance.png`；
8. 实现与验收：[api-contract](../api-contract.md)（HTTP v1 与使用案例）、[final-module-implementation](../implementation/final-module-implementation.md)、[module-reuse-matrix](../implementation/module-reuse-matrix.md)、[acceptance](../acceptance.md)、[phased-acceptance](../phased-acceptance.md)、[decisions](../decisions.md)。
