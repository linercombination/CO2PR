# 功能架构 02：文献解析、存储、召回与寻踪

日期：2026-12-31  
状态：✅ 已实现（本仓库最小闭环）。  
定位：这是**功能架构**（文献证据问答这一功能），不是整个 Agent 的整体架构；整体分层、Runtime、入口、数值与评测见 [../overall.md](../overall.md) 与 [README.md](../README.md)。

> 不含：数值预测、表格/图表级解析、OCR、向量检索与独立评测；这些属于其他功能或后续阶段。

## 1. 目标与边界

一句话：**把 Zotero 里已整理的 CO₂RR 文献变成可提问、答案带页码和原文、能一键回查原件的本地知识库。**

- 输入：Zotero 只读 metadata + 已校验的正文 PDF（146 篇）；也支持上传单个 PDF。
- 输出：带范围说明、原文摘录/归纳、页码、出处链的回答；可导出到 CLI/JSON，Web 工作台可打开原文页。
- 不做：替用户判断文献真伪；把单次实验结论普适化；自动生成未引用的结论；修改原始文献。

## 2. 架构图

![文献证据功能架构图](../diagrams/literature-evidence.png)

```mermaid
flowchart TD
  A["Zotero 只读 metadata / 项目筛选台账<br/>zotero-mapping + screening + results"] --> B["import-zotero<br/>原件 SHA-256 复核 · 角色 · 来源回执"]
  P["原始 PDF<br/>Zotero 存储路径（只读）/ 上传副本"] --> B
  B --> C["SQLite：sources / artifacts / parse_versions / pages / chunks"]
  C --> D["FTS5 索引<br/>porter + unicode61"]
  U["CLI / Web 工作台"] --> E["ask / search"]
  E --> F["范围解析<br/>all / core / topic / method / background / source:id"]
  F --> G["查询扩展<br/>中英术语别名 + 英文同义词"]
  G --> D
  D --> H["BM25 候选 → 确定性重排<br/>术语覆盖 · 标题命中 · 去重 · 每篇上限"]
  H --> I["证据窗口<br/>原文精确子串 + 页码 + chunk_uid"]
  I --> J["证据摘录（默认离线）"]
  I --> K["可选 DeepSeek 归纳<br/>claims 绑定 evidence_id · 校验失败回退"]
  J --> L["sessions / claims / citations / receipts"]
  K --> L
  L --> M["trace：claim → citation → chunk → parse_version → SHA-256 → 来源"]
  L --> N["verify：重算 SHA-256 + 重读原文页核对 quote"]
  M --> O["结果 / 回执 / 出处"]
  N --> O
```

## 3. 模块与职责

| 模块 | 职责 |
| --- | --- |
| `co2pr_nb/db.py` | SQLite schema（11 张常规表 + 1 个 FTS5 虚拟表 + 触发器）、连接、回执写入、SHA 工具 |
| `co2pr_nb/ingest.py` | Zotero 只读 metadata 读取、mapping/screening/results 导入、SHA 复核、`add_pdf` 上传、来源回执 |
| `co2pr_nb/parse.py` | Poppler `pdfinfo` + `pdftotext` 读取顺序抽取；连字/断行连字符清理；段落切块；跳过参考文献；`parse_version` 版本化；低文本页/覆盖率记录 |
| `co2pr_nb/textnorm.py` | 中英领域别名、英文缩略语/同义词、停用词、FTS5 查询构造、原文摘录窗口选择 |
| `co2pr_nb/retrieval.py` | 范围解析、FTS5 BM25 候选、确定性重排与去重、每篇上限 |
| `co2pr_nb/qa.py` | 证据窗口构建、离线证据摘录、可选 LLM 归纳与引用校验、回退、持久化、会话读取 |
| `co2pr_nb/llm.py` | DeepSeek JSON 调用边界（官方 HTTPS，无重定向；未配置时不可用） |
| `co2pr_nb/provenance.py` | `trace_session` 出处链；`verify_session` 重算哈希 + 重读原文 + 核对 quote/页/parse |
| `co2pr_nb/server.py` | 本地 HTTP 服务：静态页、状态/来源/提问/会话/trace/verify API、PDF 只读（支持 Range）、上传 |
| `co2pr_nb/web/index.html` | 单页工作台（无构建、无外部依赖）：文献库、范围、提问、引用卡片、原文跳转、出处链/核验、上传 |
| `co2pr_nb/cli.py` | 命令：init / import-zotero / add / status / list / ask / trace / verify / serve |

## 4. 数据模型（一个 SQLite）

| 表 | 作用 | 关键字段 |
| --- | --- | --- |
| `sources` | 文献实体（一行一篇） | `source_id`(record_id 或 upload-hash) · title · authors · year · venue · doi · abstract · decision · reason · reading_scope · tags · metadata_source · zotero_item_key |
| `artifacts` | 原件 PDF 与当前解析版本 | `sha256` PK · `source_id` · filename · size_bytes · storage_kind(`zotero_path`/`file_path`) · storage_uri · `current_parse_id` |
| `parse_versions` | 解析版本与质量 | `parse_id` PK · sha256 · parser · parser_version · config_hash · status(ok/partial/no_text/failed) · page_count · pages_with_text · low_text_pages · warnings |
| `pages` | 某一解析版本的页文本 | `(parse_id, page)` · text |
| `chunks` | 检索单元（段落块） | `id` · `chunk_uid` · parse_id · sha256 · source_id · page · char_start · char_end · ordinal · text |
| `chunks_fts` | FTS5 外部内容索引 | text（porter unicode61） |
| `sessions` | 一次提问 | session_id · question · scope(label) · mode · model · status · answer |
| `claims` | 回答中的每条声明 | claim_id · session_id · ordinal · text · verification(extracted/machine) |
| `citations` | 声明绑定的证据 | citation_id · session_id · claim_id · chunk_uid · ordinal · quote · page · sha256 · source_id · score |
| `retrieval_log` | 召回候选与分数 | session_id · chunk_uid · rank · score · matched_terms |
| `receipts` | 追加式回执 | receipt_id · kind · subject · payload_json · payload_sha256 · created_at |
| `meta` | schema 版本等 | key/value |

**不变式**：`chunks` 的 `char_start..char_end` 是页文本（`pages.text`）的精确切片；`citations.quote` 必须是对应 `chunks.text` 与页文本的精确子串；`artifacts.storage_uri` 指向的原件 SHA-256 必须等于 `artifacts.sha256`；`citation` 永远指向具体 `chunk_uid` 与历史 `parse_id`（重解析不删除旧版本）。

## 5. 流程细节

### 5.1 导入

1. 读 `zotero-mapping.csv`（record_id、DOI、title、decision、Zotero item/attachment key、本地路径）；读 `screening-review.csv`（reason、reading_scope）；读 `results.jsonl` 的 `pdf_sha256` 作为预期值。
2. 以 `immutable=1` 只读打开 Zotero `zotero.sqlite`，按 item key 读取标题、作者、年份、期刊、DOI、摘要、URL、标签、item type；写 `sources` 时保留 `metadata_source`。
3. 逐篇计算 PDF SHA-256，与预期值比较；通过后写入 `artifacts`（`storage_kind=zotero_path`、绝对路径）与来源回执；不复制原件。
4. 调 `ensure_parsed`：解析版本幂等（同 sha+parser+version+config 复用），新版本只新增不覆盖旧版本。
5. 单篇失败只记录在导入报告/`parse_versions`（failed/partial），不中断整批，也不删除文献记录。

### 5.2 解析与分块

- 解析器：Poppler 25.02 `pdftotext -enc UTF-8`（**读取顺序**，不用 `-layout`，避免双栏被并排拉散）；`pdfinfo` 取页数并拒绝加密/超限（400 页、120 MB）。
- 清理：Unicode 连字（ﬁ/ﬂ/ﬃ…）、跨行连字符（仅小写字母间）、行尾多余空格。清理后文本作为 `pages.text`；`verify` 重抽取时用同一清理函数。
- 分块：按空行分段 → 合并到约 900 字符（上限 1200）；过长的段落按行/句切分；跳过明显参考文献块（`References` 开头或多数行是引文）；少于 25 字符的块不建。
- 质量标记：每页非空白字符 < 80 → `low_text_pages`；有低文本页 → `status=partial`；全部无文本 → `no_text`；解析异常 → `failed`。MVP 不做 OCR，低文本页不会伪造文本。

### 5.3 检索

- 范围：`all`（排除 exclude/pending）、`core`/`topic`/`method`/`background`、`source:<record_id>`；范围写入会话与回执。
- 查询扩展：ASCII 术语 + 英文缩写/同义词（FE→faradaic efficiency、EIS→impedance、MEA→membrane electrode assembly、GDE、aem、cem、bpm、rul、her/oer、stability↔durability↔degradation 等）+ 中文领域别名（稳定性、法拉第效率、盐析、洪泛、早期预警、阻抗、膜电极等）。
- 召回：FTS5 `porter unicode61 remove_diacritics 2`，OR 查询，BM25 top-160 候选。
- 重排：`-bm25 + 2.5×命中术语数 + 0.8×标题命中`，同源去重，每篇最多 3 条，最多返回 8 条；重排完全确定性。
- 零命中：返回 `insufficient_evidence`，并说明“未命中不等于文献不存在”。

### 5.4 回答与回退

- **证据摘录（默认）**：按排序取前 5 个证据窗口；每个窗口用 `best_excerpt` 取围绕术语、对齐句界的原文片段（约 420 字符）；回答中按 `[1] [2] …` 标注，claim 文本为原文片段（仅折叠空白显示）。
- **LLM 归纳（可选）**：把问题 + 最多 8 条证据（id/title/year/venue/doi/page/excerpt）发给 DeepSeek，要求 JSON `claims[{text,evidence_ids}]` + `unsupported[]`；只接受引用给定 evidence_id 的 claim；未引用的丢弃；全部无效则回退为证据摘录。
- **模型/回退状态**：`mode` 记录 evidence/llm；`status` 记录 answered/partial/evidence_only/insufficient_evidence；`note` 写明回退原因（如未配置 Key、网络错误、非法 JSON）。
- **翻译/跨语言**：离线模式不翻译，原文摘录保留英文，UI/回答模板中文；配置 LLM 后可用提问语言归纳。未识别中文词时给出识别到的检索词，方便改写。

### 5.5 出处与核验

```text
claim → citation → chunk_uid → parse_id → parse_version(parser, version, config_hash, status)
      → artifact.sha256 → storage_uri（Zotero 附件路径 / 上传副本） → source(record_id, Zotero item key, DOI)
```

- `trace`：按会话输出每条引用的 claim、页码、quote、chunk_uid、parse 版本、SHA、文件路径、来源与 DOI。
- `verify`：对每条引用：① 重算原件 SHA-256；② 重读 `pages` 并核对 chunk 切片与 quote；③ 用当前 Poppler 重新抽取该页并核对 quote；④ 低文本页给出 warning。任何一步失败都如实报告（如 `sha256_mismatch`、`quote_not_found_in_reextracted_page`）。
- 回执：导入、提问均写 `receipts`；`ask` 回执含问题、范围、模式、模型、检索词、fts_query、证据 chunk 列表、claim 数、状态。

## 6. 已知边界

- 页面级引用，还没有 `block`/`bbox`/表格单元/图注锚点；跨长表格的单元格级引用需要 MinerU 或 equivalent，后续接入。
- 没有 OCR：扫描件/低文本页只能标记，不能读；需要 OCR 时再按页接入并标注 `parser=ocr` 与可信上限。
- 没有向量检索/重排模型；当前 FTS5 + 别名在 146 篇上可用，评测后再决定是否混合。
- 没有数值运行库、趋势/比较工具；问题若涉及“多少小时/电压/FE 数值”只能返回原文摘录，后续接入 `science_run/observation` 并分离“作者报告值”和原表值。
- 没有封存真值评测；下一步建立 20–30 条冻结问题 + 人工标注证据片段，评检索命中、引用支持度与弃答正确性。
- Web 工作台是单用户本地原型，无账户/多笔记本/并发隔离；上传仅支持 PDF；`data/` 与 `artifacts/` 不入 Git。

## 7. 与其他功能/整体架构的关系

| 关系 | 说明 |
| --- | --- |
| 上游：入口 01 | CLI/Web 把问题、scope、mode 交给 Runtime；本功能不直接面向最终用户 |
| 上游：Runtime 03 | 目标形态由 Runtime 路由到 `literature.ask` 并经工具调度；**当前 `qa.ask` 是薄运行时，直接调用本功能的检索/摘录函数** |
| 工具 04 | 目标工具：`evidence.search` / `evidence.read` / `evidence.excerpt` / `evidence.verify`；当前实现是 `retrieval.search` + `textnorm.best_excerpt` + `provenance.verify_session`，尚未统一注册/契约化 |
| 数据 08 | 写 `sources/artifacts/parse_versions/pages/chunks/sessions/claims/citations/retrieval_log/receipts`；只读原始 PDF/Zotero |
| 下/旁路：寻踪 06 | `trace` 读取本功能产生的 citation/chunk/parse 链；`verify` 重算哈希、重抽页 |
| 评测 07 | 评测只读本功能导出的 `ask` 结果/回执与封存真值；运行时不读真值 |
| 数值 05 | 数值功能独立使用 `science_run/observation`；文献中的作者报告值与运行原值不混用；同一 `source_id/DOI` 可用于关联 |
| 解析边界 | 解析器版本变化产生新 `parse_id`；旧 citation 仍指向历史 `parse_id`，不因重解析失效 |

## 8. 当前实现验收

- 全量导入：146 篇，SHA-256 146/146 与 `results.jsonl` 一致；解析 135 ok + 11 partial（低文本页标记），0 failed；3,035 页、13,398 块。
- 单测 7 项通过：导入/解析/检索/范围/证据引用/篡改检测/LLM 伪造引用回退。
- 手工/接口抽查：中文稳定性、英文洪泛、中文 EIS 预警、英文长时运行四类问题均返回引用；`verify` 5/5 通过。
- 已知限制：无 OCR、无表格/图注锚点、无向量检索、无正式评测；11 篇低文本页；文献参考文献块为启发式过滤。

