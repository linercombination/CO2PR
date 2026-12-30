# 功能架构 06：寻踪、回执与核验

日期：2026-12-31  
状态：✅ 文献引用路径已实现（trace/verify/回执）；数值/图表/评测回执与人工复核流为 ⬜ 规划。  
对应流程图：**J（结果、图表、回执和出处）**。  
整体关系：见 [../overall.md](../overall.md)；文献证据 [02](02-literature-evidence.md)；数据 [08](08-data-and-contracts.md)；评测 [07](07-evaluation.md)。

## 1. 目标

让每一个结果（答案、claim、预测、比较、图表、评测结论）都能回答四个问题：

1. **它来自什么原始材料？**（原件 SHA-256、来源/Zotero 键/路径、版本/角色/许可）
2. **经过了什么处理？**（解析器/版本/配置、分块/摘录、模型/提示版本、运行/评分参数）
3. **能否重放/复核？**（版本固定、回执、重算哈希、重读原文页）
4. **有哪些限制/未核项？**（低文本页、OCR、未验证解释、人工状态）

## 2. 引用/出处链

```mermaid
flowchart LR
  C["claim / 结果"] --> CIT["citation / 证据锚点<br/>quote · page · score"]
  CIT --> CH["chunk_uid / 证据窗口"]
  CH --> PV["parse_id / parse_version<br/>parser · version · config_hash · status"]
  PV --> ART["artifact.sha256<br/>原件字节"]
  ART --> SRC["artifact_source / source<br/>Zotero 附件键 · 路径 · record_id · DOI"]
  RES["预测/比较/图表 结果"] --> RUN["run_id · 观测物理行 · 数据 SHA<br/>参数/模型/随机种子"]
  RUN --> ART
  EV["评测结果"] --> REC["导出回执 + 封存真值/标注"]
```

文献当前链（已实现）：

```text
claim → citation → chunk_uid → parse_id → parse_version(parser, version, config_hash, status)
      → artifact.sha256 → storage_uri（Zotero 附件路径 / 上传副本） → source(record_id, Zotero item key, DOI)
```

数值链（规划）：`forecast_result/compare_result → run_id → science_observation(run_id, physical_row) → artifact.sha256 → source(uri/locator)`；图表：`chart → 数据/代码/参数哈希 → 结果回执`。

## 3. 标识与版本

| 标识 | 生成规则 | 稳定性 |
| --- | --- | --- |
| `artifact.sha256` | 原件字节 SHA-256 | 字节变则变；同一字节永远同 ID |
| `parse_id` | `p_` + hash(sha256, parser, parser_version, config_hash) | 同一文件/解析配置幂等；新版本新增 |
| `chunk_uid` | `sha[:12]:p{page}:{char_start}-{char_end}` | 固定解析版本内稳定 |
| `citation_id` / `claim_id` | 会话内序号（`cit_<session>_NN`/`c_<session>_NN`） | 会话内稳定 |
| `session_id` | `s_` + UTC 时间戳 + 随机 hex | 唯一 |
| `run_id`（规划） | 显式稳定运行 ID | 不自动重命名；不同工况分开 |
| `receipt_id` | `r_` + hash(kind, subject, payload) | 同内容幂等；追加式 |

**不变量**：`citation.quote` 必须是 `chunk.text` 与所在 `pages.text` 的精确子串；`chunk` 的 `char_start..char_end` 是页文本精确切片；`citation` 永远指向具体 `chunk_uid` 与历史 `parse_id`；不因重解析而改旧引用。

## 4. 回执（receipts）

当前表：`receipts(receipt_id PK, kind, subject, payload_json, payload_sha256, created_at)`，追加式，不覆盖历史。

| kind | subject | payload 关键内容 | 状态 |
| --- | --- | --- | --- |
| `source_import` | source_id | sha、storage_kind/uri、Zotero item/attachment key、expected_sha、sha_verified | ✅ |
| `ask` | session_id | question、scope、mode、model、status、retrieval(terms/fts_query/scope/candidate_count/reason)、evidence chunk 列表、n_claims | ✅ |
| `import`（批次） | 批次号/报告 | 导入总数/失败明细/metadata 覆盖（当前写入 artifacts/import-report.json，尚未入 receipts 表） | 🟡 |
| `tool_call` | call_id | 工具名/版本/参数/状态/结果引用/耗时 | ⬜ |
| `forecast` / `compare` / `score` | result id | as-of/delay/窗口/输入行哈希/模型版本/指标 | ⬜ |
| `chart` | chart id | 数据/代码/参数哈希、输出路径 | ⬜ |
| `eval` | eval run | 真值哈希、候选版本、指标、样本数 | ⬜ |
| `human_review` | claim/result | 复核人、结论、时间、理由、冲突 | ⬜ |

## 5. 核验（verify）

### 5.1 当前文献实现（已实现）

对会话每条 citation：
1. 重算原件 SHA-256，必须等于 `artifact.sha256` 与 `citation.sha256`；
2. 重读 `pages`，核对 `chunk` 切片与 `quote`；
3. 用当前 Poppler 重新抽取该页并核对 `quote`（同一清理函数）；
4. 低文本页 → warning（不代表语义正确）；任一硬性检查失败 → 该 citation `ok=false` 并列出 issue。

已验证：演示会话 verify 5/5 通过；测试中对原件追加字节可被 `sha256_mismatch` 捕获。

### 5.2 规划

- 数值：重算原表 SHA、核对 `run_id`/物理行/原值/单位映射；预测回执核对 as-of/delay 与输入行哈希；评分核对真值窗口/来源。
- 图表：核对数据/参数/代码哈希与输出文件哈希。
- 版本漂移提示：当原解析器/模型版本与回执不一致时，明确报告“历史版本”而不是静默重算。
- 人工复核状态流：`machine/extracted → human_verified / disputed`；保留复核人/时间/理由；冲突不覆盖旧状态，追加记录。

## 6. 核验等级（不要混为一个“已验证”）

| 维度 | 取值 | 当前 |
| --- | --- | --- |
| 身份 | `doi_asserted` vs `doi_verified` | 当前记录 Zotero DOI，未单独做 DOI 验证标记（⬜/🟡） |
| 解析 | `ok / partial / no_text / failed` + 页覆盖率 + 低文本页 | ✅ |
| OCR | `parser=ocr` + 可信上限 | ⬜（无 OCR） |
| 声明/答案 | `extracted / machine` | ✅；`human_verified/disputed` ⬜ |
| 解释 | `interpretation_verified=false` | ✅ 默认未核（文献答案不作人工语义验收） |
| 数值 | 数据/单位/as-of/评分 | ⬜ |

## 7. 失败语义与限制

- 失败必须显式：`source_file_missing`、`sha256_mismatch`、`parse_page_missing`、`stored_chunk_slice_mismatch`、`quote_not_found_in_stored_text`、`quote_not_found_in_reextracted_page`、`page_out_of_range_on_reextract`、`page_is_low_text`(warning)、`reextract_failed`(warning)。
- 不静默换源/改用新版解析/改用缓存之外的字节；不把“能回查”等同于“语义正确”。
- 文献引用只证明“这段文本在原件该页出现”；不证明作者结论正确、不证明跨实验适用。
- 当前 `verify` 读取原件较慢（每 citation 需重抽页）；批量核验需缓存/并发策略（规划）。

## 8. 当前状态

| 能力 | 状态 |
| --- | --- |
| 文献 claim→citation→chunk→parse→sha→source 链 | ✅ |
| trace CLI/HTTP | ✅ |
| verify CLI/HTTP（哈希 + 存储文本 + 重抽页） | ✅ |
| 回执（source_import、ask） | ✅ |
| 工具级/数值/图表/评测/人工复核回执 | ⬜ |
| DOI 独立核验、OCR 可信上限、人工复核 UI | ⬜/🟡 |
