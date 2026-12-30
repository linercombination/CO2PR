# 功能架构 03：LangGraph Runtime 与会话

日期：2026-12-31  
最终实现：**LangGraph** 单一 Runtime；FastAPI 为入口；会话/状态/预算/检查点/人工中断；模型只在 `plan_query`/`synthesize`；LangSmith trace。

## 1. 职责

- 唯一执行入口：所有 UI/CLI/API 请求经 FastAPI → LangGraph；不在 UI/工具中另建 RAG 或数值逻辑。
- 节点编排：`load_session → plan_query → route → literature/numeric/metadata → tool nodes → synthesize/evidence → validate_citations → persist → finalize`。
- 状态：问题/范围/模式/过滤/子查询/证据/claims/artifacts/预算/trace_id/status；`thread_id = session_id`。
- 检查点：`langgraph-checkpoint-sqlite`（`data/langgraph-checkpoints.sqlite`）；业务事实仍写项目 SQLite `sessions/claims/citations/retrieval_log/receipts`。
- 工具调度：统一工具契约/allowlist/预算/超时/回执；不直接访问数据库/原件（经工具）。
- 模型网关：DeepSeek 仅 query planning 与 evidence-grounded synthesis；不选证据/不算数值/不读真值；失败/未配置回退。
- 人工节点：View Artifact 复核、引用复核通过 interrupt/恢复；不自动通过。

## 2. Runtime 图

![Runtime](../diagrams/runtime.png)

**图解读**：Runtime 图按 1 至 4 自上而下阅读：请求经载入会话、查询规划到路由，由文献问答、数值分析、通用会话三类任务子图处理，产出链为生成 → 校验 → 落库 → 输出。图中没有画从路由指向三个子图的箭头，具体路由规则与落点见正文；第 4 组列出检查点、人工中断、预算/停止与 LangSmith（旁路）等运行时保障。检查点保存执行状态，业务事实写入项目库，LangSmith 仅作旁路观测，它们与产出链并列而不是链上节点。图中不展开字段、参数与错误码，相关细节见正文各节。

```mermaid
flowchart LR
  ENTRY["FastAPI /api/ask"] --> SM["Session Manager<br/>session_id/thread_id · scope · budget · status"]
  SM --> PLAN["plan_query<br/>规则 + LLM：语言/意图/约束/改写/子查询"]
  PLAN --> ROUTE{"route"}
  ROUTE -->|"literature"| LIT["Literature 子图"]
  ROUTE -->|"numeric"| NUM["Numeric 子图"]
  ROUTE -->|"metadata"| META["Metadata 查询"]
  LIT --> TOOLS["Tool Dispatcher<br/>allowlist · schema · budget · timeout"]
  NUM --> TOOLS
  TOOLS --> T1["evidence.* / provenance.*"]
  TOOLS --> T2["run.* / forecast.* / compare.* / artifact.*"]
  T1 --> DB[("SQLite + FTS5 + FAISS")]
  T2 --> DB
  LIT --> GEN["evidence / synthesize"]
  GEN --> VAL["validate_citations<br/>无效 claim 丢弃/回退/abstain"]
  VAL --> PERSIST["persist<br/>sessions/claims/citations/receipts + LangSmith trace id"]
  PERSIST --> OUT["响应"]
  SM --> CK[("LangGraph checkpoints SQLite")]
  SM -. trace .-> LS["LangSmith"]
  GEN -. 可选 .-> LLM["DeepSeek（仅证据窗口）"]
```

## 3. 关键节点

| 节点 | 职责 | 约束 |
| --- | --- | --- |
| `load_session` | 创建/恢复 session；校验输入/scope/mode/budget | 问题 1–1000 字符；scope 合法；不读 sealed |
| `plan_query` | 语言/意图/数值约束/scope/子查询/英文改写 | 规则+LLM 双路；记录 prompt/model；失败回退别名；只用于召回 |
| `route` | 显式 mode 优先（literature/evidence/llm/trend/compare/metadata） | 不把数值计算交给 LLM；不越过 scope |
| `retrieve_bm25`/`retrieve_dense` | FTS5/BM25 + bge-m3/FAISS top100；metadata filter | 候选/分数入 retrieval_log/trace |
| `rrf`/`rerank`/`diversify` | RRF(k=60) → bge-reranker-v2-m3(top40) → 去重/每篇≤3/MMR | 记录参数/版本/延迟 |
| `expand`/`assemble_context` | 父块/章节/页扩窗；evidence_span；6–8 条/约 4–6k tokens | 原文用不可信数据分隔符；不拼跨页假引用 |
| `synthesize`/`evidence` | evidence 模式（不调用 LLM）或 DeepSeek claims JSON（evidence_ids） | 无有效引用丢弃；无 claim 回退/abstain；不引用外部知识 |
| `validate_citations` | 校验 evidence_id/quote/page/parse/sha；verify 可后续复核 | 失败不写入有效 claim |
| `persist` | 写 sessions/claims/citations/retrieval_log/receipts/tool_calls/artifacts；LangSmith run id | 业务事实为本地 SQLite；回执追加 |
| `numeric` 子图 | `run.query(as-of,delay) → forecast/compare → View Artifact` | 预测不读未来/真值；评分只在显式事后 |
| `human review` | Artifact 表单/引用复核（interrupt→resume） | 写 human_reviews；不自动通过 |

## 4. 状态/预算/错误

- `state`：`session_id/thread_id`、question、scope、mode、filters、subqueries、evidence_ids、claims、artifacts、budget、trace_id、status、note。
- 预算：候选 ≤100+100；子查询 ≤3；最终证据 ≤8；每篇 ≤3；claims ≤8；模型 1 次 synthesis；工具/模型超时/重试写回执。
- 错误：无命中→`insufficient_evidence`；模型/网络/JSON 失败→回退 evidence+note；工具失败→状态/原因；不静默换源。
- 人工中断：View Artifact/复核表单可挂起；恢复后继续；session/checkpoint 可恢复。

## 5. LangSmith 关系

- LangSmith 记录 LangGraph 节点/工具/模型输入输出/evidence_ids/延迟；项目/环境分离（dev/test）。
- 本地 `receipts`/evidence chain 仍是事实源；回执写 `langsmith_run_id`；测试真值不进 LangSmith 运行时可见数据集。
- 关闭模型/无 Key 时：evidence 模式仍能运行；LangGraph 节点不依赖 DeepSeek。

