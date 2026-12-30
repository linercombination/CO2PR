# 语料与来源

快照日期：2026-12-31  
数据库：`data/notebook.sqlite`（本机，不入 Git）  
导入报告：`artifacts/import-report.json`（本机）

## 1. 语料概况

| 指标 | 数值 |
| --- | ---: |
| 文献（sources） | 146 |
| 原件 PDF（artifacts） | 146 |
| 原件总大小 | 594.6 MB |
| SHA-256 校验 | 146 / 146 与 `results.jsonl` 的 `pdf_sha256` 一致 |
| 重复 SHA | 0 |
| 缺失文件 / 解析失败 | 0 / 0 |
| 解析状态 | 135 完整（ok）· 11 含低文本页（partial） |
| 页数 | 3,035 |
| 检索块（chunks，已跳过参考文献） | 13,398 |
| decision 分布 | core 38 · topic 17 · method 78 · background 13 |

## 2. Metadata 完整性（如实记录，不补造）

| 字段 | 有值 / 146 | 缺失说明 |
| --- | ---: | --- |
| 标题 title | 146 | — |
| 作者 authors | 146 | — |
| 年份 year | 146 | — |
| 期刊 venue | 146 | — |
| DOI | 125 | 21 篇未记录 DOI（见下），保留空值 |
| 摘要 abstract | 144 | F0634、F0635 无摘要 |
| Zotero item key | 146 | — |
| 筛选 decision / reason / reading_scope | 146 | 来自 `screening-review.csv` |

无 DOI 的 21 篇：`F0561, F0562, F0563, F0566, F0604, F0606, F0620, F0645, F0647, F0648, F0649, F0652, F0657, F0660, F0671, F0674, F0678, F0679, F0680, F0681, F0682`。它们多为方法/背景类文献（含预印本/会议/工具类条目），这些条目未在 Zotero 中记录 DOI；本 MVP 不根据题名猜测 DOI。

## 3. 来源与读取方式

- 原始 PDF：Zotero 本机存储 `C:\Users\16976\Zotero\storage\...`，由 `zotero-mapping.csv` 的 `zotero_item_key` / `zotero_attachment_key` / `zotero_local_file` 定位；本仓库只记录绝对路径与 SHA-256，不复制、不修改。
- Metadata：Zotero `zotero.sqlite`，以 `mode=ro&immutable=1` 只读打开；读取的字段：title、creators、date、publicationTitle、DOI、abstractNote、url、itemType、tags。
- 筛选信息：`E:\CO2PR\docs\CO2PR-686-PDF-first\screening-review.csv` 的 `reason`、`reading_scope`；`zotero-mapping.csv` 的 `decision`；`results.jsonl` 的 `pdf_sha256` 用作导入校验。
- 旧仓库为归档，详见 [archive.md](archive.md)。

## 4. 解析质量与已知缺口

11 篇含低文本页（`status=partial`），低文本页已标记、未做 OCR，检索可能不完整：

| record_id | decision | 页数 | 低文本页 | 备注 |
| --- | --- | ---: | --- | --- |
| F0099 | topic | 32 | 3, 5 | 图像/示意图较多 |
| F0107 | core | 7 | 7 | 末页 |
| F0159 | core | 17 | 2 | 图像/示意图页 |
| F0175 | core | 23 | 4 | 图像/示意图页 |
| F0505 | background | 37 | 37 | 末页 |
| F0524 | method | 26 | 11, 16 | 表格/图页 |
| F0555 | method | 120 | 93 | 单页 |
| F0562 | method | 67 | 48, 58 | 图页 |
| F0564 | method | 13 | 12, 13 | 末两页 |
| F0633 | method | 20 | 20 | 末页 |
| F0664 | method | 27 | 23 | 末页 |

其他限制：仅解析正文 PDF（未纳入 SI、XLSX 源表、图内曲线）；页级引用，无 bbox/表格单元/图注锚点；参考文献块按启发式跳过（可能误删少部分正文，已从 15,889 块降至 13,398 块）；中文提问依赖 `textnorm.py` 的领域别名表。

## 5. 许可与使用边界

- 原始 PDF 的版权/许可以各出版方与项目获取台账为准；本仓库不分发 PDF、不重新发布全文，仅在本机进行文本索引与证据问答。
- 导入的 146 篇为项目筛选台账中的保留文献（core/topic/method/background）；不含 exclude/pending。
- Zotero 元数据与附件仅用于本项目研究；如后续写回 Zotero（标签/笔记），只通过其 CLI/MCP，禁止直接写 `zotero.sqlite`。

## 6. 复现命令

```powershell
python -m co2pr_nb status --db data\notebook.sqlite
python -m co2pr_nb list --db data\notebook.sqlite --decision core --limit 10
python -m co2pr_nb ask --db data\notebook.sqlite "What causes flooding in MEA CO2 electrolyzers?"
```

完整重建见 [README](../README.md#重建语料可选) 或 `scripts\rebuild_corpus.ps1`。
