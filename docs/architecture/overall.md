# 整体架构（Agent Architecture）

日期：2026-12-31  
状态：**当前实现 + 目标架构**（明确标注哪些已落地、哪些仍是规划）  
范围：整个 CO₂RR 科研智能体系统——入口、单一 Runtime/会话、功能服务、共用本地工具、数据与存储、结果/回执/寻踪、独立评测。各功能内部细节见 [functional/](functional/) 与 [README.md](README.md)。

> **2026-12-31 技术栈选定（v0.2，待实现）**：交互工作台二开 Open Notebook（保留我们的 citation/trace/PDF 服务）；解析用 MinerU；Runtime 用 LangGraph；观测/开发集评测用 LangSmith（本地封存真值保留）；输出图表/表单/数字化用 View Artifact。当前代码仍为 v0.1 的文献证据闭环；模块任务、阶段与验收见 [../development-plan.md](../development-plan.md)。

## 1. 系统定位与边界

研究目标（导师题目）：**科研智能体辅助的 CO₂ 电还原稳定性表征与时序预测**。本项目的系统定位是**混合式科研智能体**：

- **智能体**负责理解请求、组织证据、规划/调用工具、汇总回答；
- **确定性程序**负责数据校验、单位换算、数值计算、检索排序、模型推理与回执；
- **LLM 只做受约束的归纳/表达**，不接触评测真值，不负责“决定什么是证据”。

当前实际落地的是 **文献证据问答 MVP**：Zotero 146 篇已核验文献 → 解析/索引 → 检索 → 带页码/原文引用的回答 → 回查原件。

下列部分已在旧仓库有研究基础、但在本仓库仍是**规划**：数值趋势预测、条件比较、评分、独立评测与封存真值、通用 Agent Runtime（规划/工具循环/子任务/记忆/检查点）、多笔记本/HTTP API/MCP。

## 2. 设计原则

1. **原件是唯一事实源，解析/索引是可重建派生层**：任何回答、图表、预测都应能回到原件字节（SHA-256）与版本化的解析/运行记录。
2. **单一 Runtime 与会话**：CLI、Web、未来 API/MCP 都调用同一个 Runtime；Runtime 不绕过共用工具直接读写数据；功能通过工具复用。
3. **确定性优先，模型受证据约束**：检索、排序、单位、计算、评分由确定性代码完成；LLM 只拿当前请求的有限证据窗口做归纳，校验失败/无 Key/网络失败时回退并说明。
4. **证据与真值隔离**：文献证据、数值观测、评测真值/人工标注分域管理；评测真值运行时不可读；不把测试信息泄漏给检索/模型。
5. **原始文献只读、最小权限**：Zotero 原始 PDF/库只读；不修改原文件；只有上传副本进入 `data/sources/`；不把整篇 PDF 发给外部模型（只发证据窗口）。
6. **可回执、可复现**：每个导入/解析/回答/运行/评测都留下回执（hash、版本、参数、范围）；版本固定、不静默覆盖。
7. **渐进实现、诚实标注**：当前阶段只把“文献证据闭环”做完整；数值、评测、完整 Runtime 按路线补齐；文档中区分 ✅ 已实现 / 🟡 部分 / ⬜ 规划。
8. **本地优先**：单机 Python + SQLite + 文件系统即可运行；DeepSeek 为可选外部依赖；不引入向量库/消息队列/容器作为 MVP 前提。

## 3. 总体架构图

![整体架构](diagrams/overall.png)

```mermaid
flowchart TB
  subgraph L1["L1 交互与入口（D）"]
    CLI["CLI · co2pr_nb<br/>init / import-zotero / add / ask / trace / verify / serve"]
    WEB["本地 Web 工作台<br/>文献库 · 提问 · 引用 · 原文跳转 · 核验"]
    API["后续 HTTP API / MCP / 其他工作台 ⬜"]
  end
  subgraph L2["L2 单一 Runtime 与会话（E）"]
    RT["Runtime 入口 run(mode, request)<br/>当前：qa.ask / server 路由 🟡"]
    SES["会话管理 Session<br/>范围 · 预算 · 状态 · 持久化 ✅"]
    ROUTE["路由/执行器<br/>literature.ask ✅ / trend · compare ⬜"]
    CTX["上下文与记忆<br/>当前证据窗口 · 会话状态 · 回执/标注"]
    DISP["工具调度<br/>allowlist · schema · 预算 · 回执 🟡"]
    MODEL["模型网关（可选）<br/>DeepSeek · 证据约束 · JSON 校验 · 回退 🟡"]
  end
  subgraph L3["L3 功能服务"]
    LIT["文献证据服务 ✅<br/>导入 · 解析 · FTS5 · 检索 · 问答"]
    NUM["数值分析服务 ⬜<br/>运行库 · 趋势 · 比较 · 评分"]
    EVAL["独立评测服务 ⬜<br/>封存真值 · 人工标注 · 指标"]
    PROV["寻踪与核验 ✅ 文献<br/>trace · verify · receipts"]
  end
  subgraph L4["L4 共用本地工具（I）"]
    T1["evidence.search / read / excerpt / verify ✅"]
    T2["provenance.trace ✅"]
    T3["source.import / source.parse ✅"]
    T4["run.* / forecast.* / compare.* / chart.* ⬜"]
  end
  subgraph L5["L5 数据与存储（C）"]
    DB["SQLite 项目库<br/>sources / artifacts / parse_versions / pages / chunks<br/>sessions / claims / citations / receipts<br/>science_run / observation ⬜"]
    FILES["原件文件<br/>Zotero 路径（只读）/ data/sources 上传副本"]
    TRUTH["封存真值与人工标注<br/>独立存储 · 运行时不可读 ⬜"]
    EXT["外部只读/可选<br/>Zotero SQLite（immutable）· DeepSeek API"]
  end
  CLI --> RT
  WEB --> RT
  API --> RT
  RT --> SES --> ROUTE
  ROUTE --> LIT
  ROUTE --> NUM
  ROUTE --> EVAL
  LIT --> PROV
  NUM --> PROV
  LIT --> DISP
  NUM --> DISP
  PROV --> DISP
  DISP --> T1
  DISP --> T2
  DISP --> T3
  DISP --> T4
  ROUTE --> CTX
  CTX --> SES
  ROUTE --> MODEL
  T1 --> DB
  T2 --> DB
  T3 --> DB
  T3 --> FILES
  T4 --> DB
  EVAL --> TRUTH
  EVAL -. 导出结果/回执 .-> DB
```

> 状态标记：✅ 已实现；🟡 部分/雏形；⬜ 规划。`EVAL → DB` 为虚线表示评测只读导出结果/回执、不写回运行时库、运行时也不读取真值。

## 4. 分层职责

| 层 | 职责 | 当前实现 | 详见 |
| --- | --- | --- | --- |
| L1 交互与入口 | 接收用户输入/上传；展示答案与引用；调用 Runtime；不承载业务逻辑 | CLI 9 个命令 + 本地 Web 工作台（文献库/提问/引用/原文/核验/上传） | [01-interaction-workspace.md](functional/01-interaction-workspace.md) |
| L2 Runtime 与会话 | 单一入口、会话状态、模式路由、工具编排、上下文/记忆、预算、模型网关、回执 | 🟡 文献问答薄运行时（`qa.ask`）；会话/claims/citations/receipts 持久化；无通用规划器/子任务/检查点 | [03-runtime-session.md](functional/03-runtime-session.md) |
| L3 功能服务 | 各科研功能内部的领域逻辑与边界 | ✅ 文献证据；⬜ 数值；⬜ 评测；✅ 文献寻踪 | 各功能文档 |
| L4 共用本地工具 | 确定性、可复用、有类型契约的工具；Runtime 经此访问数据/原件 | 🟡 文献/解析/追溯工具已在用（尚未形成统一注册表）；数值/图表工具 ⬜ | [04-shared-tools.md](functional/04-shared-tools.md) |
| L5 数据与存储 | 事实源、派生索引、会话/回执、评测真值、原件文件 | ✅ 文献库 schema；⬜ 运行/评测表 | [08-data-and-contracts.md](functional/08-data-and-contracts.md) |
| 横切：寻踪/评测/质量/安全 | 引用链、回执、版本、核验、评测隔离、许可/隐私 | 文献引用链 ✅；评测 ⬜；安全边界已定 | [06](functional/06-provenance-receipts.md)、[07](functional/07-evaluation.md) |

## 5. 请求生命周期（以文献问答为例，当前已实现）

```text
Web/CLI 提问(+scope+mode)
  → Runtime 创建 session（question/scope/mode/budget）
  → 范围解析 all/core/topic/method/background/source:<id>
  → 查询扩展（中英术语别名 + 英文缩写/同义词）
  → evidence.search：FTS5 BM25 top-160 → 确定性重排 → 每篇≤3 → ≤8 条
  → evidence.excerpt：对齐句界的原文精确子串（约 420 字符）
  → 默认：evidence 模式（claims = 原文摘录）
     可选：LLM 归纳（只给证据窗口；claims 必须绑定 evidence_id；失败回退）
  → 持久化 sessions / claims / citations / retrieval_log / receipt
  → 返回 answer + claims + citations（含页码、quote、pdf_url、trace 入口）
  → 之后可独立 trace（出处链）与 verify（重算 SHA-256 + 重读原文页）
```

关键点：Runtime 不直接读 PDF/不自己拼 SQL；检索/摘录/核验通过工具层；模型只看到最终证据窗口；所有状态与回执落库。当前 `qa.ask` 是这一生命周期的**薄实现**；通用 Runtime 的目标形态见 [03-runtime-session.md](functional/03-runtime-session.md)。

### 5.1 数值请求生命周期（规划）

```text
问题/任务（run_id、as-of、delay、窗口、模型） → Runtime 会话
  → run.query（只读 as-of 可见行）→ forecast.trend / compare.conditions
  → 结果（原预测/裁剪值/观测分开） + 图表 + 回执（as-of、delay、数据哈希、模型版本）
  → forecast.score（仅在显式事后模式读取真值窗口）
  → 独立评测只读导出回执与封存真值
```

详见 [05-numeric-analysis.md](functional/05-numeric-analysis.md)。

## 6. 功能划分与用户流程映射

用户给出的 A–L 流程对应到功能架构如下：

| 流程节点 | 功能架构 | 当前状态 |
| --- | --- | --- |
| A 上传正文、SI、原表 | 01 交互 / 02 文献（Zotero 导入、上传） | ✅ 正文 PDF；SI/源表 ⬜ |
| B 原件、来源和版本化解析 | 02 文献 | ✅ 页级解析；表格/图注/OCR ⬜ |
| C SQLite 文献、运行、证据 | 02 / 05 / 08 | 文献+证据 ✅；运行/观测 ⬜ |
| D CLI 或后续工作台 | 01 交互 | ✅ CLI + 本地 Web；API/MCP ⬜ |
| E 单一 Runtime 与会话 | 03 Runtime | 🟡 薄运行时；通用编排/记忆/子任务 ⬜ |
| F 趋势预测 | 05 数值 | ⬜ |
| G 条件比较 | 05 数值 | ⬜ |
| H 文献问答 | 02 文献 | ✅（离线证据摘录；DeepSeek 可选） |
| I 共用的本地工具 | 04 工具 | 🟡 文献/追溯工具；数值/图表 ⬜ |
| J 结果、图表、回执和出处 | 06 寻踪 | 文献 ✅；数值/图表/评测回执 ⬜ |
| K 独立评测 | 07 评测 | ⬜ |
| L 封存真值与人工标注 | 07 评测 | ⬜ |

功能总览图：[diagrams/functions.png](diagrams/functions.png)。

## 7. 数据所有权与边界

| 数据 | 所有者 | 位置 | 写规则 | Runtime 访问 |
| --- | --- | --- | --- | --- |
| 原始 PDF / Zotero 库 | 用户 / Zotero | Zotero 存储；上传副本 `data/sources/` | 只读；导入不复制 Zotero 原件；上传副本按 SHA 命名 | 经工具只读 + 哈希复核 |
| 文献 metadata / 筛选台账 | Zotero + 项目台账 | 导入时写入 `sources` | 只读来源；缺失留空，不猜 | 只读 |
| 解析版本 / 页文本 / 检索块 | 文献功能 | 项目库 `parse_versions/pages/chunks` | 追加；同 (sha, parser, version, config) 幂等；重解析新增版本 | 经检索工具只读 |
| 会话 / claims / citations / 回执 | Runtime | 项目库 `sessions/claims/citations/retrieval_log/receipts` | 追加；引用绑定证据；回执含哈希 | 读写 |
| 运行 / 观测（raw/规范值） | 数值功能 | 项目库 `science_run/observation/source`（⬜） | 原值不可改；缺失不填补；单位显式 | 经数值工具只读 |
| 评测真值 / 人工标注 | 评测 | 独立受保护存储（⬜） | 仅评测维护；带哈希/版本 | **不可读** |
| 结果 / 图表 / 导出 | Runtime/评测 | `artifacts/`（Git 忽略） | 新文件/回执；不覆盖历史 | 读写 |
| 代码与文档 | 开发 | Git 仓库 | 架构改动同步文档/决策 | — |

**隔离规则**：评测运行时不进入 LLM/检索上下文；运行时不能读取评测真值库；评测不直接查询可变运行库，只读导出结果/回执；`artifacts/`、`data/` 不入 Git。

## 8. 接口与契约

- **入口契约**：`question`（1–1000 字符）、`scope`（all/core/topic/method/background/source:<id>）、`mode`（auto/evidence/llm）；返回 `session_id/status/mode/answer/claims/citations/retrieval/note`。当前 CLI/HTTP 已实现；未来 API 复用同一 Runtime 契约。
- **工具契约**：统一 envelope `{tool, arguments, session_id?, scope?, budget?}` → `{status, data/evidence, error, receipt_id}`；schema 校验、allowlist、参数上限、确定性、无隐藏网络；错误分类（invalid/ not_found/ insufficient_evidence/ source_unavailable/ hash_mismatch/ timeout/...）。详见 [04-shared-tools.md](functional/04-shared-tools.md)。
- **证据/引用契约**：`evidence_id`/`citation_id` 指向 `chunk_uid`（或运行行/单元格）；`quote` 必须是原文精确子串；citation 含 `page/sha256/source_id/score`；claim 无有效引用即丢弃/拒答。详见 [06-provenance-receipts.md](functional/06-provenance-receipts.md)。
- **回执契约**：`receipts(receipt_id, kind, subject, payload_json, payload_sha256, created_at)` 追加写；ask 回执固定问题、范围、模式、模型、检索词、证据、状态；数值/评测回执另行扩展，仍绑定版本/哈希。
- **版本与迁移**：`meta.schema_version`；解析版本 `parse_id = f(sha, parser, version, config_hash)`；重解析不删旧证据；未来新增运行/评测表时按迁移脚本与版本记录。
- **失败语义**：未命中 → `insufficient_evidence`（不声称不存在）；模型失败 → 回退证据摘录并 `note`；原件缺失/哈希不符 → `verify` 报错；不静默换源/覆盖。

## 9. 当前实现状态与差距

| 层/能力 | 已实现 | 缺口（规划） | 风险/备注 |
| --- | --- | --- | --- |
| 入口 | CLI 9 命令、Web 工作台、PDF 分页/上传 | HTTP API、MCP、认证、多用户/多笔记本 | 单机本地原型 |
| Runtime | 文献问答薄运行时、会话/claims/citations/回执持久化、模型校验/回退 | 通用路由/规划器、工具注册与调度、预算统一、检查点、子任务/记忆、可选工具循环 | 当前 `ask` 内部直接调用检索模块，未走统一工具 dispatcher |
| 文献证据 | 146 篇导入、Poppler 解析、FTS5、证据摘录、可选 DeepSeek、trace/verify | 表格/图注/bbox、OCR、SI、向量/混合检索、跨论文深度比较 | 11 篇低文本页；参考文献启发式过滤可能误删 |
| 数值 | 旧仓库研究基础；本仓库暂无 | 运行/观测库、趋势、比较、评分、图表、防泄漏 | 不可宣称已实现 |
| 工具 | 文献/解析/追溯函数已在用 | 统一注册表/契约/工具级回执；数值/图表/导出工具 | 当前部分通过直接函数调用 |
| 寻踪 | 文献 citation 链、trace/verify、SHA 重算、重抽页核对 | 数值/图表/评测回执、人工复核状态流、版本漂移提示 | 页级引用；OCR 仅 warning |
| 评测 | 7 个单元测试 + 手工抽查（verify 5/5） | 封存真值/标注、冻结问题集、指标、独立 runner | 当前无正式评测结论 |
| 数据 | 文献库 schema（11 表 + FTS5） | 运行/观测表、评测隔离库、迁移/备份、归档策略 | 单库 WAL；未做并发多用户 |

## 10. 质量属性与非功能约束

- **安全/隐私/许可**：只在本机处理；Zotero 只读（`immutable=1`）；不把整篇 PDF/全文发给外部模型，只发最小证据窗口；LLM 可关闭；原始 PDF 不随仓库分发；回执/数据库不入 Git。
- **可复现**：版本化解析、SHA-256、回执固定参数；检索/重排确定性；LLM 模式记录模型/提示/证据，但模型输出本身不完全可复现，评测以证据与回执为准。
- **性能/规模**：当前 146 篇 / 3,035 页 / 13,398 块；FTS5 + 本地 SQLite 查询快；单次提问最多 8 条证据、每篇 3 条、约 420 字符摘录；未做压力测试/大语料基准。
- **健壮性**：无命中/模型失败/文件缺失/哈希不符都有明确状态；`failed` 解析可重试；重解析不删除旧版本；不静默回退到未授权来源。
- **可观测性**：sessions/claims/citations/retrieval_log/receipts 可回放；Web 显示 session、出处链、verify 结果；无监控面板/指标导出（规划）。
- **可扩展性**：新增功能 = 功能架构文档 + 工具契约 + 数据表/契约 + 测试 + 更新 `overall`/`functions` 图；不允许功能绕过 Runtime/工具直连数据。
- **测试**：7 个单元测试覆盖导入/解析/检索/范围/引用绑定/篡改检测/LLM 伪造引用回退；真实语料 146 篇导入校验 + 手工 4 题/verify；独立评测待建。

## 11. 演进顺序（摘要）

1. **P1 评测与 AI 归纳**：配 Key 对比 evidence vs LLM；建 20–30 条冻结问题与证据标注；把 `qa.ask` 抽成正式 Runtime/工具调度。
2. **P2 解析增强**：bbox/章节、MinerU 表格/图注（按需）、低文本页 OCR；SI 纳入。
3. **P3 数值功能**：运行/观测库、趋势/比较/评分/图表，接入同一 Runtime + 工具 + 回执。
4. **P4 评测闭环**：封存真值/人工标注、独立 runner、指标与对照。
5. **P5 工作台与扩展**：多笔记本、API/MCP、可选 Zotero 写回；再评估向量混合/子任务/记忆。

完整路线见 [../roadmap.md](../roadmap.md)；功能细节见 [functional/](functional/) 各篇。
