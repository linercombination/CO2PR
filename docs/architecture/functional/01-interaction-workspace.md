# 功能架构 01：交互与工作台

日期：2026-12-31  
最终实现：**Open Notebook 二开前端** + 我们的 **FastAPI** 后端；保留 citation/trace/PDF 服务与 View Artifact 渲染。

## 1. 职责边界

- UI 层只负责：笔记本/来源浏览、范围选择、提问、答案与引用展示、PDF 跳页、trace/verify 视图、View Artifact 渲染、人工复核表单、上传/导入入口。
- 不持有 RAG/证据/数值逻辑；不直接读 SQLite/原件；不把 Open Notebook 自带 RAG/向量库/数据库当事实源。
- 后端由我们的 FastAPI 提供；所有事实与回执写项目 SQLite；Open Notebook 只做 UI。

## 2. 架构图

![交互与工作台](../diagrams/interaction.png)

**图解读**：交互图按 1 至 3 自上而下阅读：请求沿 Open Notebook UI → FastAPI → LangGraph Runtime 进入后端，工作台侧呈现引用与证据、PDF 定位、trace 查看与 Artifact 交互。UI 不持有 RAG、证据或数值逻辑，也不直接读项目库与原件；保留服务承接 search、citation、PDF，事实与回执写入项目 SQLite，sealed 对运行时不可见。工作台能力与服务各自成组，不画在请求链路上，因此本图是请求、能力与边界的压缩视图。图中不展开字段、参数与错误码，相关细节见正文各节。

```mermaid
flowchart LR
  U["研究者"] --> UI["Open Notebook 二开 UI<br/>Next.js/React：notebook · source · chat · citation · PDF · trace · verify · artifacts"]
  UI --> API["我们的 FastAPI 后端"]
  API --> LG["LangGraph Runtime"]
  LG --> CORE["证据/检索/数值/Artifact 服务"]
  API --> PDF["/pdf/<sha> 只读原件服务（Range）"]
  UI --> ART["ArtifactRenderer<br/>Flint chart · 表格 · JSON Schema 表单 · 时间线 · 证据卡"]
  ART --> API
  API --> DB[("SQLite 项目库 / 回执 / output_artifacts")]
```

## 3. 最终接口

完整契约（请求/响应字段、鉴权、错误与每个接口的使用案例）见 [API 契约与使用案例](../../api-contract.md)；本表是摘要。数值运行读取 `/api/runs*`、作业 `/api/jobs*` 与上传接口以该文档为准。

| 方法与路径 | 作用 | 输出/说明 |
| --- | --- | --- |
| `POST /api/ask` | 提问/数值任务 | `{question, scope, mode, numeric?}` → `{session_id,status,mode,answer,claims,citations,artifacts?,retrieval,note,langsmith_run_id}` |
| `GET /api/session/<id>` | 会话回放 | 答案/claims/citations/artifacts |
| `GET /api/trace/<id>` | 出处链 | claim→citation→evidence_span→parse→SHA→source |
| `POST /api/verify` | 核验引用/工件 | `{target_type, target_ref, levels?}` → 重算 SHA、重读/重抽页、quote/bbox 校验；写 `verify` 回执 |
| `GET /api/sources?q=&decision=` | 来源列表 | 文献/角色/解析状态/PDF URL |
| `GET /api/source/<id>` | 单篇详情 | metadata、摘要、decision/reason、解析/原件/哈希 |
| `POST /api/uploads` | 上传 PDF/SI/源表/图 | multipart；只读原件→副本/SHA→artifact→解析/回执→job_id |
| `GET /api/artifacts`、`GET /api/artifacts/<artifact_id>?revision=` | View Artifact 读取 | 列表/按 `(artifact_id, revision)` 返回 data/spec/provenance；带哈希校验 |
| `POST /api/artifacts/<artifact_id>/recompute` | 权威重算 | `{expected_revision, params}` → 调后端工具重算 → 新 revision/artifact + 回执；前端不自行算权威值 |
| `POST /api/review` | 人工复核 | claim/artifact 的 human_verified/disputed；写 human_reviews |
| `GET /pdf/<sha>` | 只读 PDF | 仅 DB 中 artifact；支持 Range；`#page=N` 跳页 |
| `GET /api/health` | 健康检查 | 组件状态（DB/FAISS/LangSmith/MinerU） |

> 实施范围以 [API 契约](../../api-contract.md) 的“实施阶段”列为准：首期（P0–P6）实现健康检查、来源、文献问答、会话、文献 trace/verify、PDF、上传/作业与文献人工复核；`/api/runs*`、numeric `/api/ask`、`/api/artifacts*`、`/recompute`、`co2pr runs ingest` 与 ArtifactRenderer 后置到 P7。

保留现有 CLI（init/import-zotero/add/status/list/ask/trace/verify/serve）或改为调用 FastAPI；新增受控 `co2pr runs ingest`（P7；见 [API 契约](../../api-contract.md)）；不改变数据契约。


## 4. 交互流程

1. Open Notebook 侧栏展示来源/笔记本；来源列表来自 `/api/sources`；单篇详情来自 `/api/source/<id>`。
2. 提问：`/api/ask`（scope/mode）；展示答案、claims、引用卡片（标题/作者/年份/页码/DOI/quote）、回答状态（ answered/partial/evidence_only/insufficient_evidence）、LangSmith trace 链接。
3. 引用卡片：打开原文对应页（`/pdf/<sha>#page=N`）、查看出处链/核验引用；引用高亮由 evidence_span 的 page/bbox/char 提供。
4. 数值/图表：返回 artifact_id → ArtifactRenderer 用 Flint 渲染交互图；as-of/delay/筛选等交互回调 `POST /api/artifacts/<artifact_id>/recompute` 由后端工具重算；导出 PNG/SVG/CSV + provenance。
5. 人工复核：View Artifact 表单（JSON Schema）提交到 `/api/review`，写 `human_reviews` 与 `verification`。
6. 上传/导入：Open Notebook 添加来源或上传接口 → artifact 入库（main/SI/source_data/figure）→ 解析/索引/回执。

## 5. 与 Open Notebook 的集成边界

- **只 fork 前端**（Next.js/React）；API client 指向我们的 FastAPI；保留 Open Notebook 的 notebook/source/chat UI 作为壳。
- 不接它的 RAG/向量库/数据库为事实源；不运行它的后端作为第二业务后端（如需要，只作为 UI 适配层，最终以我们的 FastAPI 为准）。
- 自定义组件：citation 卡片、PDF 跳页、trace/verify、ArtifactRenderer（Flint/表格/表单/时间线/证据卡）、范围/筛选。
- 映射：Open Notebook 的 notebook/source/chat 对象映射到我们的 `sources/sessions/claims/citations`；不复制事实。
- 集成验收：来源→提问→引用→PDF→trace/verify 全链路；Open Notebook 默认 RAG 不参与回答；同一 `/api/ask` 返回与 CLI 一致。

## 6. 安全与边界

- 本地/受控部署；如需对外使用需加认证/限流；公开部署不在范围。
- `/pdf/<sha>` 只按 DB artifact 查找，不接受任意路径；上传校验 PDF/文件类型与大小；前端转义 PDF 文本（不可信数据）。
- 不把整篇 PDF/评测真值传给模型或 LangSmith；LangSmith trace 只记录必要片段/问题/模型 IO。
- `data/`、`artifacts/`、`evals/dev`、`evals/sealed`、`evals/runs`、`.env` 不入 Git（`evals/runner/` 代码入库）。
