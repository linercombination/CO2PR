# 功能架构 04：共用的本地工具

日期：2026-12-31  
状态：🟡 **部分/雏形**。文献检索/摘录/追溯/导入/解析已作为函数在用；统一工具注册表、契约 envelope、工具级回执尚未落地。  
对应流程图：**I（共用的本地工具）**。  
整体关系：见 [../overall.md](../overall.md)；Runtime 通过工具访问数据；功能文档：文献 [02](02-literature-evidence.md)、数值 [05](05-numeric-analysis.md)、寻踪 [06](06-provenance-receipts.md)。

## 1. 设计目标

- **确定性**：工具内部不调用 LLM（模型网关是 Runtime 的可选组件），同一输入/版本 → 同一输出。
- **本地优先**：工具只读本地 DB/原件；外部网络仅出现在显式适配器（来源导入、模型网关），不隐藏在检索/计算里。
- **类型契约**：统一请求/响应 envelope；参数/结果 schema 校验；明确错误码；输出可序列化。
- **可追溯**：每次调用写回执（输入哈希、版本、范围、参数、输出引用）；结果携带 evidence/run/parse id。
- **可复用**：CLI、Web、未来 API、Runtime 都调用同一工具；功能不重复实现。
- **最小权限**：工具只访问允许的表/原件；不接触评测真值；不写 Zotero；不任意读文件/URL。

## 2. 工具契约（目标）

```json
// 请求
{"tool": "evidence.search", "session_id": "s_...", "arguments": {"question": "...", "scope": "core", "limit": 8}, "budget": {"max_calls": 1}}

// 响应
{"status": "ok", "data": {"matches": [{"chunk_uid": "...", "page": 8, "score": 3.2, "excerpt_span": [0, 420]}]}, "error": null, "receipt_id": "r_..."}
```

- 错误码（目标）：`invalid_request`、`not_found`、`insufficient_evidence`、`source_unavailable`、`hash_mismatch`、`parse_mismatch`、`budget_exceeded`、`timeout`、`provider_error`、`internal_error`。
- 状态与文档中的返回语义一致；不把异常伪装成空结果。
- 工具版本：`tool_name@version`；契约变更记入 `docs/decisions.md` 与 `08-data-and-contracts.md`。

## 3. 工具目录

| 工具（目标名） | 作用 | 对应现有实现 | 状态 |
| --- | --- | --- | --- |
| `source.import.zotero` | Zotero 只读 metadata + 映射/台账导入、SHA 复核 | `ingest.import_zotero` | ✅ 已在用（未包 envelope） |
| `source.import.upload` | 上传 PDF 副本入库/解析 | `ingest.add_pdf` + server upload | ✅ 已在用 |
| `source.parse` | Poppler 解析 + 版本化 + 分块 | `parse.ensure_parsed` | ✅ 已在用 |
| `source.list/status/detail` | 查询来源/统计/单篇详情 | CLI/DB 查询 + `/api/sources` | 🟡 查询逻辑散在 CLI/server |
| `evidence.search` | 范围解析 + 双语扩展 + FTS5 BM25 + 重排 | `retrieval.search` | 🟡 内部函数，无 envelope/回执 |
| `evidence.read` | 按 chunk/page 读取窗口 | `qa.ask` 内证据窗口 + provenance 页文本 | 🟡 未独立 |
| `evidence.excerpt` | 句界对齐的原文精确摘录 | `textnorm.best_excerpt` | 🟡 内部函数 |
| `evidence.verify` | 重算 SHA + 重读 pages + 重抽页 + 核对 quote | `provenance.verify_session` | ✅ 可用（CLI/HTTP） |
| `provenance.trace` | claim→citation→chunk→parse→sha→source 链 | `provenance.trace_session` | ✅ 可用（CLI/HTTP） |
| `evidence.ask` | 完整文献问答（证据摘录/LLM 归纳/回退/持久化） | `qa.ask` | ✅ 可用（作为薄 Runtime） |
| `run.ingest` | 作者 TXT/TSV/XLSX 运行入库：原值/物理行/单位映射 | 旧仓库研究基础 | ⬜ 本仓库未实现 |
| `run.read` / `run.query` | 按 run/as-of 读取观测；原值/规范值 | 旧仓库 `run_store` | ⬜ |
| `forecast.trend` | 给定时点/延迟的趋势基线预测 | 旧仓库研究基础 | ⬜ |
| `compare.conditions` | 同窗跨运行比较（覆盖/差异） | 旧仓库研究基础 | ⬜ |
| `forecast.score` | 配对实际值评分（MAE/中位/P90 等） | 旧仓库研究基础 | ⬜ |
| `chart.render` | 标准图表 + 数据哈希/参数回执 | 旧仓库绘图脚本 | ⬜ |
| `receipt.export` | 导出/校验回执与结果 | 无 | ⬜ |
| `eval.*` | 评测数据/运行/指标 | 无 | ⬜（独立服务，不经 Runtime 读真值） |

> 现有工具的代码位置：`co2pr_nb/ingest.py`、`parse.py`、`retrieval.py`、`textnorm.py`、`qa.py`、`provenance.py`。目标是通过 Dispatcher 统一调用，而非让功能互相直接 import。

## 4. 调用流

```mermaid
flowchart LR
  RT["Runtime / Executor"] --> DISP["Tool Dispatcher<br/>allowlist · schema · budget · timeout"]
  DISP --> T1["source.* / evidence.* / provenance.*<br/>✅ 文献路径"]
  DISP --> T2["run.* / forecast.* / compare.* / chart.*<br/>⬜ 数值路径"]
  T1 --> DB[("SQLite 项目库")]
  T1 --> FS["原件只读
(Zotero 路径 / data/sources)"]
  T2 --> DB
  T1 --> RC["receipts / 回执"]
  T2 --> RC
  DISP --> RC
```

## 5. 关键约束

1. **模型不即工具**：检索/摘录/数值/校验全为确定性；模型归纳由 Runtime 的 Model Gateway 完成，不放入工具内部。
2. **范围与 allowlist**：文献工具只接受 `all/core/topic/method/background/source:<id>`；不允许任意 SQL/URL/路径；原件只按 artifact 登记的 SHA 访问。
3. **输出带引用**：证据类输出必须带 `chunk_uid/page/sha256/source_id`；数值输出带 `run_id/row/参数/数据哈希`；图表输出带数据/代码/参数哈希。
4. **预算/超时**：检索 top-160、每篇 ≤3、总 ≤8、摘录约 420 字符；模型 1 次调用、90s；数值工具未来定超时/范围。
5. **幂等与版本**：解析/入库按 `(sha, parser, version, config)` 幂等；重复导入复用；重解析新增版本；工具回执追加写。
6. **错误语义**：未命中/证据不足/原件缺失/哈希不符分开；不静默换源、不伪造结果。
7. **测试**：每个工具需契约测试 + 失败路径测试；真实语料验证单独记录，不进入离线单测。

## 6. 扩展一个工具的检查清单

- [ ] 写功能架构/接口契约与失败模式；更新 08 数据表与 06 回执。
- [ ] 在 Dispatcher 注册 name/version/schema/allowlist/预算。
- [ ] 确定性实现；不得调用 LLM/隐藏网络；不得写评测真值/原文献。
- [ ] 输出 evidence/run id 与回执；错误码映射。
- [ ] 单元测试 + 真实样本验证；更新整体/功能图与决策记录。

## 7. 当前实现差距

- 无统一注册表/Dispatcher：`qa.ask` 直接调用 `retrieval.search`/`textnorm`，`server` 直接调用 `provenance`；工具级回执只有 `ask` 回执。
- 无统一 envelope/错误码：函数直接抛 ValueError/RuntimeError；CLI/HTTP 各自映射。
- `source.*` 工具不是独立 API（由 CLI 命令/导入函数承担）。
- 数值/图表/导出工具尚未实现。

**下一步**：先用一层薄包装把现有文献函数注册为 `evidence.search/read/excerpt/verify` 与 `provenance.trace`，返回统一 envelope 与回执；再让 Runtime/CLI/Web 只通过 Dispatcher 调用（行为不变，边界先到位）。
