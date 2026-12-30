# 功能架构 03：单一 Runtime 与会话

日期：2026-12-31  
状态：🟡 **部分/雏形**。当前文献问答路径已有薄运行时与持久化；通用路由、工具调度、检查点、记忆、子任务仍为规划。  
对应流程图：**E（单一 Runtime 与会话）**。  
整体关系：见 [../overall.md](../overall.md)；功能：文献 [02](02-literature-evidence.md)、数值 [05](05-numeric-analysis.md)、工具 [04](04-shared-tools.md)。

## 1. 目标

为所有入口（CLI/Web/未来 API/MCP）提供**唯一**的执行与状态管理入口：

- 一次请求 = 一个 `session_id`；会话记录问题、范围、模式、预算、工具/模型轨迹、claims/citations、状态与回执；
- 通过显式模式路由到功能执行器（文献问答/趋势预测/条件比较等）；
- 通过共享工具调度访问数据库/原件/模型；不直接写 SQL、不绕过工具；
- 有预算、超时、失败回退、可审计回执；
- 模型网关独立，只接收证据窗口；评测真值对 Runtime 不可见。

## 2. 当前实现（诚实的“薄运行时”）

| 能力 | 当前实现 | 状态 |
| --- | --- | --- |
| 文献问答入口 | `co2pr_nb/qa.py::ask(db, question, scope, mode, provider)` | ✅ 可用 |
| 会话持久化 | `sessions / claims / citations / retrieval_log / receipts` | ✅ |
| 模型网关 | `co2pr_nb/llm.py::complete_json`（DeepSeek，可选；失败/未配置回退） | ✅ 基础 |
| 模式路由 | CLI/HTTP 的 `ask` 直接进 `qa.ask`；`mode=evidence/llm/auto` | 🟡 仅文献 |
| 工具调度 | `qa.ask` 内部直接调用 `retrieval.search` / `textnorm.best_excerpt`；`trace/verify` 为独立函数 | 🟡 未统一 |
| 预算 | 固定：8 条证据、每篇 3 条、5 条摘录、问题 ≤1000 字符、模型输出校验；无统一预算对象 | 🟡 |
| 上下文/记忆 | 当前问题 + 证据窗口 + 会话回执；无跨会话记忆、无检查点 | 🟡 |
| 子任务/子代理 | 无 | ⬜ |
| 检查点/恢复 | 无（会话结果已持久化，但不能从中断继续执行） | ⬜ |
| 速率/超时/重试 | 模型 HTTP 超时 90s、无重定向；无重试；检索本地 | 🟡 |

**结论**：当前是“文献问答的薄运行时”，不是完整通用 Agent Runtime；但接口/数据已经按 Runtime 思路组织（session/claims/citations/receipts），可以渐进演进，不需要推倒。

## 3. 目标 Runtime 结构

![Runtime](../diagrams/runtime.png)

```mermaid
flowchart TD
  IN["入口请求<br/>question / scope / mode / run_ref"] --> SM["Session Manager<br/>创建 session · 预算 · 状态"]
  SM --> ROUTER["Router / 执行器选择<br/>显式 mode 优先；未指定时规则/规划器"]
  ROUTER --> LIT["Literature Executor<br/>范围 → 检索 → 证据 → 归纳/摘录"]
  ROUTER --> NUM["Numeric Executor ⬜<br/>as-of 查询 → 趋势/比较 → 评分"]
  LIT --> DISP["Tool Dispatcher<br/>allowlist · schema · 预算 · 超时 · 回执"]
  NUM --> DISP
  DISP --> TOOLS["共用本地工具 I"]
  DISP --> DB[("项目 SQLite / 原件")]
  LIT --> MODEL["Model Gateway（可选）<br/>证据窗口 · JSON 校验 · 回退"]
  SM --> CTX["Context / Memory<br/>当前证据 · 会话状态 · 回执/标注"]
  SM --> REC["Receipts<br/>session / tool / model / 输出版本"]
  ROUTER --> REC
  TOOLS --> OUT["结果 / claims / citations / 图表"]
  OUT --> REC
  OUT --> RESP["响应入口"]
```

### 3.1 组件职责

| 组件 | 职责 | 不做什么 |
| --- | --- | --- |
| Session Manager | session_id、问题/范围/模式、状态机、预算、结果与回执持久化 | 不直接检索/不直接调模型 |
| Router / Executor | 把请求路由到文献/数值等执行器；显式模式优先，未来支持意图识别/计划 | 不做证据判断/不做数值计算 |
| Literature Executor | 调 `evidence.search/read/excerpt`，组织证据窗口；evidence 模式产 claims；llm 模式交模型网关；校验引用 | 不读评测真值；不改原件 |
| Numeric Executor | 读 `run.*`/`forecast.*`/`compare.*`；处理 as-of/delay/窗口；分离预测与真值评分 | 不读取未来行；不把文献值当原表值 |
| Tool Dispatcher | 工具注册表、allowlist、参数/结果 schema、预算/超时、调用回执 | 不包含领域逻辑；不自行决定证据 |
| Model Gateway | 组装受约束请求、调用 DeepSeek、解析 JSON、校验 evidence_id、失败信号 | 不发整篇 PDF；不让模型选证据/读真值 |
| Context / Memory | 当前问题/范围/证据窗口/工具输出；会话状态；持久回执/标注；未来记忆策略 | 不跨会话默认共享；不把评测真值写入记忆 |
| Receipts | 追加式记录输入、版本、参数、输出哈希、状态 | 不覆盖历史；不作为隐藏全局状态 |

## 4. 会话生命周期

```mermaid
stateDiagram-v2
  [*] --> created
  created --> routing: 校验输入/范围/预算
  routing --> retrieving: literature.ask
  routing --> executing: numeric（规划）
  retrieving --> evidence_ready
  evidence_ready --> synthesizing: mode=llm 且配置 Key
  evidence_ready --> answered: evidence 模式
  synthesizing --> answered: claims 有效
  synthesizing --> evidence_ready: 模型/校验失败 → 回退
  evidence_ready --> insufficient_evidence: 零命中/无有效证据
  answered --> persisted
  insufficient_evidence --> persisted
  executing --> answered: 数值结果/图表（规划）
  persisted --> verified: 独立 trace/verify（可多次）
  persisted --> [*]
```

- `status` 值（当前文献路径）：`answered / partial / evidence_only / insufficient_evidence / execution_failed`；模型回退时 `mode=evidence` 并在 `note` 说明。
- 数值路径规划：`predicted / compared / scored / insufficient_data / failed`（不复用文献 status 语义，另定 schema）。
- 任何失败都保留已产生内容（部分证据/回执），不写成成功；不把零命中写成不存在。

## 5. 预算、超时与失败语义

| 项 | 当前 | 目标 |
| --- | --- | --- |
| 问题长度 | 1–1000 字符 | 保持；长任务需任务编号 |
| 证据数 | ≤8（每篇 ≤3），摘录 ≤5 | 可按问题类型配置；写入回执 |
| 摘录窗口 | 约 420 字符，句界对齐 | 可配；保留原文精确子串 |
| 模型调用 | 1 次 JSON 归纳；超时 90s；无重定向 | 可选多轮/工具循环（须预算+轨迹）；默认不做自主循环 |
| 重试 | 无 | 数值任务有限重试/断点；模型失败回退，不盲目重试 |
| 超时/取消 | 当前同步请求 | 长任务：job id、取消、检查点；超时统一错误 |
| 失败回退 | 无 Key/网络/非法 JSON → 证据摘录 + note | 保持；数值失败不伪造值（abstain） |

## 6. 上下文与记忆

- **工作上下文**：问题、scope、检索词、候选证据、最终证据窗口、模型输出（若有）；在当前请求内有效。
- **会话状态**：`sessions` + `retrieval_log` + `claims/citations`；可供 `/api/session`、trace/verify、评测导出。
- **项目记忆**（规划）：回执、人工标注、决策记录、可复用的文献/运行索引；写入需明确来源/版本。
- **不做**：跨用户/跨会话隐式记忆；把对话历史自动塞进检索/模型；把评测真值/标签写成“知识”。
- **模型可见范围**：只看到本次问题 + 最多 8 条证据窗口；不看到整库、不看到其他会话、不看到真值；不会让模型决定召回范围（范围由用户/Runtime 显式给出）。

## 7. 子任务/多 Agent（规划）

- 当前明确**不做**子代理编排；单一 Runtime 串行执行，降低不确定性和审计复杂度。
- 若后续引入：子任务只能经 Runtime 创建，继承会话范围与预算；子任务返回结构化结果 + evidence/ref 引用；不得共享可变状态/评测真值；父任务负责汇总与回执；必须记录父子关系/输入输出/取消/失败。

## 8. 与当前代码映射 & 演进步骤

| 目标组件 | 当前代码 | 缺口/下一步 |
| --- | --- | --- |
| Runtime 入口 | `qa.ask`（文献）；`cli.main`/`server.Handler` 分发 | 抽出 `runtime.run(mode, request)`；统一错误/状态/预算 |
| Tool Dispatcher | 无；直接函数调用 | 建 `tools/` 注册表 + envelope + 回执；把 `retrieval.search`、`best_excerpt`、`provenance.verify/trace` 包成工具 |
| Model Gateway | `llm.complete_json` + `qa._llm_claims` | 独立 `model.py`，记录 model/prompt 版本；禁止直连 |
| Session/Memory | `db.open_db` + `_persist` + `get_session` | 增加 `tool_calls/checkpoints`（规划）；会话列表 UI |
| Numeric Executor | 无 | 按 [05](05-numeric-analysis.md) 接 run store/工具 |
| 评测隔离 | 无 | 评测 runner 只读导出 + 真值库；Runtime 不读真值 |

**优先顺序**：先把文献路径的“直接调用”改成 Dispatcher/工具契约（不改行为，只改边界）→ 加会话/工具回执 → 再做数值与评测；不要先上复杂自主 Agent 循环。
