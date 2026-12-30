# 架构文档索引

日期：2026-12-31  
适用范围：CO2PR Notebook（干净重启项目）以及其后续向完整科研智能体演进的架构基线。

> 说明：原先的 `docs/architecture.md` 只覆盖“文献解析、存储、召回与问答”，属于**功能架构**，已迁移为 [functional/02-literature-evidence.md](functional/02-literature-evidence.md)。本目录补充**整体架构**（整个 Agent 的分层、Runtime、功能划分、工具、数据、评测与边界）并完善各功能架构。

## 1. 两类架构文档

| 类别 | 回答的问题 | 文档 |
| --- | --- | --- |
| **整体架构** | 系统由哪些层组成？Agent 如何从入口经 Runtime 调用功能与工具？数据/回执/评测如何隔离与闭环？当前实现到哪一步？ | [overall.md](overall.md) |
| **功能架构** | 每个功能内部怎么工作、输入输出、数据与算法边界、失败模式、已实现/规划 | `functional/` 下 8 篇 |
| **功能总览图** | 功能之间的依赖、状态与责任边界 | [diagrams/functions.png](diagrams/functions.png) |
| **整体架构图** | 分层与运行时全景 | [diagrams/overall.png](diagrams/overall.png) |

## 2. 状态图例

所有图和表使用同一套状态标记，**不把规划当已实现**：

| 标记 | 含义 |
| --- | --- |
| ✅ 已实现 | 当前 `E:\CO2PR-Notebook` 代码与真实 146 篇语料跑通，有测试/实测证据 |
| 🟡 部分/雏形 | 有代码或接口，但覆盖面窄、非通用实现，或只在单条路径验证 |
| ⬜ 规划 | 仅有架构设计/旧仓库研究基础，本仓库尚未实现 |

## 3. 功能架构文档

| # | 文档 | 对应流程图节点 | 状态 | 核心职责 |
| --- | --- | --- | --- | --- |
| 01 | [交互与工作台](functional/01-interaction-workspace.md) | A、D | ✅ 已实现（CLI + 本地 Web） | 输入、上传、范围选择、提问、引用展示、原文跳转 |
| 02 | [文献解析、存储、召回与寻踪](functional/02-literature-evidence.md) | A→B→C（文献）、H、J | ✅ 已实现（MVP 闭环） | Zotero 导入、版本化解析、SQLite/FTS5、证据问答、trace/verify |
| 03 | [单一 Runtime 与会话](functional/03-runtime-session.md) | E | 🟡 部分/雏形 | 请求路由、会话状态、工具编排、模型网关、预算与失败回退；当前仅文献问答薄运行时 |
| 04 | [共用的本地工具](functional/04-shared-tools.md) | I | 🟡 部分/雏形 | 确定性工具契约、目录、调用规则、回执；当前仅文献/追溯工具 |
| 05 | [数值分析：趋势预测与条件比较](functional/05-numeric-analysis.md) | F、G、C（运行） | ⬜ 规划 | 运行/观测库、预测、比较、评分、图表；严格防泄漏 |
| 06 | [寻踪、回执与核验](functional/06-provenance-receipts.md) | J | ✅ 文献路径已实现；数值/评测待接 | 引用链、版本固定、回执、verify 与失败语义 |
| 07 | [独立评测与封存真值](functional/07-evaluation.md) | K、L | ⬜ 规划（当前只有单元测试） | 封存真值/人工标注、评测协议、指标、隔离 |
| 08 | [数据与契约](functional/08-data-and-contracts.md) | C（全量） | ✅ 文献表已实现；运行/评测表规划 | 一个项目库的表结构、文件存储、ID/哈希、版本与迁移 |
| 09 | [View Artifact（交互式输出工件）](functional/09-view-artifacts.md) | J、I、前端 | ⬜ 规划（Flint 已选定） | 模型/工具输出 JSON → 前端渲染交互图表/表单/时间线/证据卡；Flint 选型、provenance、导出、数字化 |
| 10 | [RAG / 检索问答（最终方案）](functional/10-rag-pipeline.md) | H、I、C | 最终方案（FTS5/证据摘录为已实现基础） | 16 个子模块：切块、过滤、查询理解、BM25+dense、RRF、rerank、多样性、上下文、生成、引用、失败、多跳、表格/SI、评测 |

## 4. 用户流程 A–L 对照

```text
A 上传正文、SI、原表 ─┐
B 原件、来源和版本化解析 ─┼─→ C SQLite 文献、运行、证据 ──→ I 共用本地工具
D CLI 或后续工作台 → E 单一 Runtime 与会话 → F 趋势预测 / G 条件比较 / H 文献问答 → I
I → J 结果、图表、回执和出处 → K 独立评测 ← L 封存真值与人工标注
```

| 节点 | 落在哪篇功能架构 | 当前状态 |
| --- | --- | --- |
| A 输入（Zotero/上传） | 01、02 | ✅ |
| B 版本化解析 | 02 | ✅（页级；无表格/图注/OCR） |
| C SQLite 文献/运行/证据 | 02、05、08 | 文献/证据 ✅；运行表 ⬜ |
| D CLI / 工作台 | 01 | ✅ 本地 Web/CLI；后续 API/MCP ⬜ |
| E 单一 Runtime 与会话 | 03 | 🟡 文献问答薄运行时；通用编排/记忆/子任务 ⬜ |
| F 趋势预测 | 05 | ⬜ |
| G 条件比较 | 05 | ⬜ |
| H 文献问答 | 02 | ✅（离线证据摘录；DeepSeek 归纳可选） |
| I 共用本地工具 | 04 | 🟡 文献/追溯工具已在用；数值/图表工具 ⬜ |
| J 结果、图表、回执与出处 | 06 | 文献引用链 ✅；数值/图表回执 ⬜ |
| K 独立评测 | 07 | ⬜（当前仅 7 个单元测试 + 手工核验） |
| L 封存真值与人工标注 | 07 | ⬜（尚未建立评测集/标注库） |

> 最终模块实现表（系统 S01–S13 + RAG R01–R16）：[../final-module-implementation.md](../final-module-implementation.md)；开发计划：[../development-plan.md](../development-plan.md)；模块复用/二开总表：[../module-reuse-matrix.md](../module-reuse-matrix.md)。

## 5. 推荐阅读顺序

1. [overall.md](overall.md)：先看整体分层、请求生命周期与状态边界。
2. [diagrams/overall.png](diagrams/overall.png)、[diagrams/functions.png](diagrams/functions.png)：两张总图。
3. [functional/02-literature-evidence.md](functional/02-literature-evidence.md)：当前唯一完整实现的功能，作为其他功能细化的样板。
4. [functional/03-runtime-session.md](functional/03-runtime-session.md) 与 [functional/04-shared-tools.md](functional/04-shared-tools.md)：Agent 化的关键缺口。
5. 规划功能：[05-numeric-analysis.md](functional/05-numeric-analysis.md)、[07-evaluation.md](functional/07-evaluation.md)。
6. 跨功能的契约与数据边界：[06-provenance-receipts.md](functional/06-provenance-receipts.md)、[08-data-and-contracts.md](functional/08-data-and-contracts.md)。

## 6. 架构图源与再生成

- 功能架构图（文献问答）：[diagrams/literature-evidence.png](diagrams/literature-evidence.png)，由 `scripts/draw_architecture.py` 生成。
- 整体/功能/运行时/数值/评测图：`docs/architecture/diagrams/*.png`，由 `scripts/draw_architectures.py` 生成（见脚本内注释）。
- 文档中的 Mermaid 图是同一架构的可编辑版本；PNG 用于直接预览。

## 7. 维护规则

- 修改架构、表结构、Runtime 路由、工具契约、评测隔离方式时，必须同步更新本目录的对应文档，并在 `docs/decisions.md` 记录决策。
- 功能架构各篇的“当前状态”必须与代码一致；未实现部分写“规划”，不写“已实现”。
- 新增功能时：先写功能架构（职责/接口/数据/失败模式），再实现代码与测试，最后补图。
