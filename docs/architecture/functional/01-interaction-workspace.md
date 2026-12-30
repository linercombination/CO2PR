# 功能架构 01：交互与工作台（入口）

日期：2026-12-31  
状态：✅ CLI 与本地 Web 已实现；HTTP API / MCP / 多用户工作台 ⬜ 规划。  
对应流程图：**A（上传/输入）**、**D（CLI 或后续工作台）**。  
整体关系：见 [../overall.md](../overall.md)；本功能只做交互，不承载检索/证据/数值逻辑。

## 1. 职责边界

- 接收用户输入：问题、范围（scope）、模式（evidence/llm/auto）、上传 PDF、筛选/查看来源。
- 调用 Runtime，不直接读数据库/原件；唯一例外是 `/pdf/<sha>` 只读服务（校验 DB 中存在该 artifact 后返回原件字节，支持 Range，供浏览器按页查看）。
- 展示结果：答案、claims、引用卡片、页码、原文片段、DOI、来源详情、出处链、核验结果。
- 不负责：检索排序、证据选择、模型归纳、数值计算、评测真值读取。

## 2. 组件图

```mermaid
flowchart TD
  U["研究者"] --> CLI["CLI · python -m co2pr_nb<br/>init/import-zotero/add/status/list/ask/trace/verify/serve"]
  U --> WEB["Web 工作台（单页，无构建）<br/>文献库 · 范围 · 提问 · 引用 · 核验 · 上传"]
  WEB --> API["本地 HTTP 服务 co2pr_nb/server.py<br/>/api/status · /api/sources · /api/ask · /api/session · /api/trace · /api/verify · /api/upload"]
  CLI --> RT["Runtime（当前为 qa.ask / 命令分发）"]
  API --> RT
  RT --> TOOLS["共用本地工具 / 功能服务"]
  TOOLS --> DB[("SQLite 项目库")]
  TOOLS --> FILES["原件文件（只读）"]
  API --> PDF["/pdf/<sha> 只读服务<br/>仅服务已入库 artifact，支持 Range"]
  PDF --> FILES
  API --> UI["index.html（静态单页）"]
```

## 3. CLI 契约（已实现）

| 命令 | 作用 | 关键参数 |
| --- | --- | --- |
| `init` | 初始化 SQLite schema | `--db` |
| `import-zotero` | Zotero 映射/台账导入 146 篇（SHA 校验 + 解析） | `--db --mapping --screening --zotero-db --results [--limit] [--no-parse] [--report]` |
| `add` | 上传/添加单个 PDF（复制到 `data/sources/`） | `--db FILE [--title --doi --authors --year --venue]` |
| `status` | 语料/解析/metadata/LLM 状态 | `--db` |
| `list` | 来源列表（可按 decision/search 过滤） | `--db [--decision] [--search] [--json]` |
| `ask` | 提问（默认 auto：无 Key 走证据摘录） | `--db QUESTION [--scope] [--mode] [--json]` |
| `trace` | 查看会话出处链 | `--db --session [--json]` |
| `verify` | 重算哈希 + 重读原文页核对引用 | `--db [--session] [--limit] [--json]` |
| `serve` | 启动本地 Web 工作台 | `--db [--host] [--port]` |

## 4. HTTP API（已实现，本地 127.0.0.1）

| 方法与路径 | 作用 | 说明 |
| --- | --- | --- |
| `GET /` | 单页工作台 | `co2pr_nb/web/index.html`，无外部静态资源 |
| `GET /api/status` | 统计与 LLM 状态 | sources/pages/chunks/metadata/parse_status |
| `GET /api/sources?q=&decision=` | 来源列表 | 标题/作者/DOI/期刊/筛选/解析状态/PDF URL |
| `GET /api/source/<source_id>` | 单篇详情 | 作者、年份、期刊、DOI、摘要、decision/reason、解析/原件/哈希 |
| `POST /api/ask` | 提问 | JSON：`{question, scope, mode}` → 同 CLI JSON 返回 |
| `GET /api/session/<session_id>` | 读取已持久化会话 | 重载答案与引用 |
| `GET /api/trace/<session_id>` | 出处链 | claim → citation → chunk → parse → sha → 来源 |
| `GET /api/verify/<session_id>` | 核验引用 | 哈希 + 存储文本 + 当前 Poppler 重抽页 |
| `GET /pdf/<sha256>` | 只读 PDF | 仅 DB 中已登记 artifact；`#page=N` 跳页；支持 Range 206 |
| `POST /api/upload?filename=&title=` | 上传 PDF | 仅接受 `%PDF-`，≤60 MB 请求；服务端复制到 `data/sources/<sha>.pdf` 并解析 |

## 5. 交互流程

1. **打开工作台**：拉取 `/api/status` 与 `/api/sources`，渲染统计、decision 过滤、来源列表。
2. **选范围**：`all/core/topic/method/background` 或点击单篇后“只用此篇提问”（`source:<id>`）；范围显示在顶栏并随请求提交。
3. **提问**：`POST /api/ask`；等待期间显示检索/核对状态；返回后显示模式（证据摘录/AI 归纳）、状态（已回答/部分/证据不足）、答案文本与引用卡片。
4. **读证据**：引用卡片展示标题/作者/年份/期刊/页码/DOI/原文片段；可复制原文片段、打开原文对应页；回答下方可“查看出处链”“核验引用”。
5. **看来源**：点击侧栏条目 → 单篇详情（metadata、摘要、筛选理由、解析质量、SHA、原件位置、PDF 打开、限定此篇提问）。
6. **上传**：文件选择器 → `POST /api/upload` → 服务端校验/保存/解析 → 刷新列表；重复 SHA 返回 `duplicate`。

## 6. 安全与边界

- 服务默认只绑定 `127.0.0.1`；无认证、无多用户；不应暴露到公网。
- `/pdf/<sha>` 只按 DB 登记的 SHA 查找，不接受任意路径；上传以 `%PDF-` 开头校验，文件名清洗；无动态 HTML 注入（前端 `esc()` 转义）。
- 不把整篇 PDF 发给模型；模型请求只由 Runtime 的模型网关发往 DeepSeek（如启用）。
- 上传副本存 `data/sources/`，原始上传文件不被修改；`data/`、`artifacts/` 不入 Git。
- 当前无 CSRF/限流/会话认证；本地单用户假设。

## 7. 当前状态与待完善

| 能力 | 状态 | 说明 |
| --- | --- | --- |
| CLI 9 命令 | ✅ | `python -m co2pr_nb` |
| 本地 Web 工作台 | ✅ | 来源/范围/提问/引用/原文/出处链/核验/上传 |
| PDF Range 服务 | ✅ | 浏览器内打开对应页 |
| 会话历史列表/回放 UI | ⬜ | 后端已有 sessions/`/api/session`，前端仅当前对话 |
| 多笔记本/项目隔离 | ⬜ | 当前单库单工作台 |
| HTTP API/MCP/外部工作台 | ⬜ | 设计上复用 Runtime 契约，不改核心 |
| 认证/权限/限流 | ⬜ | 本地单用户原型 |
| 引用在 PDF 内高亮 | ⬜ | 当前只跳转到页，不做坐标高亮 |
| 流式回答/长任务 | ⬜ | 当前同步请求；长数值任务未来需任务编号/进度 |

## 8. 与整体架构的接口

- 入口只依赖 Runtime 的请求/响应契约（`question/scope/mode` → `session_id/status/mode/answer/claims/citations`）；不直接依赖检索/模型实现。
- 当前 CLI 的 `import/add/status/list/trace/verify` 直接调用功能函数/DB 查询；未来统一到 Runtime/工具契约；Web 的 ask/trace/verify 已通过 Runtime/功能函数。
- 任何新前端必须复用同一 Runtime；不得在客户端实现检索/证据选择或直接读 SQLite。
