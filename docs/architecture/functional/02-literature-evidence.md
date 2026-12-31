# 功能架构 02：文献解析、存储与证据

日期：2026-12-31  
最终实现：Zotero 只读导入 + SI/源表 artifact；**MinerU** 主解析（Poppler 回退）；`parse_units`/`evidence_span`/SQLite 证据链。RAG 检索与问答见 [10-rag-pipeline.md](10-rag-pipeline.md)。

## 1. 职责

- 文献/元数据/筛选导入：`sources`（DOI、作者、年份、期刊、摘要、decision/reason/reading_scope、tags、Zotero item）。
- 原件与资产：正文、SI、源表、图表原图以 `artifacts` 登记（SHA-256、角色、大小、来源、版本、许可、路径/URI）；原件只读、不存 BLOB。
- 版本化解析：MinerU 产出 `parse_units`（section/paragraph/table/table_cell/figure_caption/equation/bbox/page/section_path）；Poppler 回退；`parse_versions` 记录 parser/版本/配置/覆盖率/OCR。
- 证据：`evidence_span`（精确 quote、page、bbox、char、parse_id）；引用/回执/verify；RAG/答案都引用它。
- 不做：RAG 检索策略（10 文档）、数值计算（05）、评测真值（07）。

## 2. 架构图

![文献解析与证据](../diagrams/literature-evidence.png)

**图解读**：文献图按 1 至 4 自上而下阅读：Zotero、SI/源表与上传副本汇入带 SHA 的原件，经 MinerU/Poppler 生成 `parse_versions`、`parse_units` 与 `pages`，再由 `chunks` 经 `evidence_span`、`claims`、`citations` 到 `verify` 串起证据链。证据链在图中只画主链，正文的完整出处链还包含 chunk、parse_version 等环节，并回溯到原件 SHA 与来源。第 4 组虚线框列出原件只读、表格与图注独立、引用可定位等约束，它们贯穿来源、解析与证据链，不参与箭头链路。图中不展开字段、参数与错误码，相关细节见正文各节。

```mermaid
flowchart TD
  Z["Zotero 只读 metadata + mapping/screening/results"] --> S["sources<br/>146 篇 + decision/reason/tags"]
  P["原始 PDF / SI / 源表 / 图"] --> A["artifacts<br/>sha256 · role(main/si/source_data/figure) · version/license/source/URI"]
  A --> AS["artifact_source / 来源回执"]
  S --> A
  A --> PARSE["MinerU 主解析（Poppler 回退）<br/>parse_versions/parse_units"]
  PARSE --> CH["chunks / evidence_span<br/>页/块/表格/图注锚点"]
  CH --> FTS["FTS5 / FAISS 索引（可重建）"]
  CH --> EV["claims/citations/trace/verify"]
  EV --> R["回执 + 出处链"]
```

## 3. 数据与规则

### 3.1 导入

- Zotero metadata：`zotero.sqlite` 以 `immutable=1` 只读；title/creators/date/publicationTitle/DOI/abstractNote/url/type/tags。
- 项目台账：`zotero-mapping.csv`（record_id/DOI/title/decision/Zotero item/attachment/路径）、`screening-review.csv`（reason/reading_scope）、`results.jsonl`（预期 `pdf_sha256`）。
- 146 篇正文已核验（SHA 146/146；594.6 MB）；SI/源表/图可由本机已有文件或上传导入，role/来源/版本/许可入 artifact/source；**缺失保留 UNKNOWN，不猜 DOI/作者/单位**。
- 同一 SHA 幂等；同 SHA 多来源/角色写 `artifact_source`/link；版本不同均保留。

### 3.2 解析

- **MinerU 主解析**：`parse_units` 保留 section/paragraph/table/table_cell/figure_caption/equation 与 bbox/page/section_path；表格独立、不摊平；图注/坐标轴文字可检索；图内数值不靠 OCR 猜。
- **Poppler 回退/基线**：`pdftotext -enc UTF-8` 读取顺序；清理连字/断行连字符；页文本存 `pages`；用于 MinerU 失败/简单文本/校验回退。
- 版本：`parse_id = hash(sha, parser, parser_version, config_hash)`；同配置幂等；新版本新增，不删旧引用；解析失败可重试。
- 质量：`status`（ok/partial/no_text/failed）、`low_text_pages`、OCR 标记/可信上限；`warnings`；缺页/覆盖率入回执。

### 3.3 证据/引用

- `evidence_span`：`parse_id/unit_id/chunk_uid/locator/char_start/char_end/bbox/page/quote/quote_sha256/sha256`；quote 必须是原文精确子串；跨 unit 拆多条，不拼假引用。
- `claim → citation → evidence_span → chunk/parse_unit → parse_version → artifact.sha256 → source`；`verify` 重算 SHA、重读/重抽页、核对 quote/bbox/page；低文本/OCR 只 warning。
- 引用卡片显示标题/作者/年份/页码/DOI/quote；UI 可打开原文页；`interpretation_verified=false` 默认（引用不等于语义正确）。

### 3.4 SI / 源表 / 图

- SI：role=`si`；可与正文分开索引/过滤；解析/页/图注锚点独立；不继承正文许可。
- 源表：role=`source_data`；保留原值/物理行/单位/缺失；可作为 run store 输入（05）；不写入正文索引冒充作者报告值。
- 图表原图：role=`figure`；索引 caption；数字化另做 `digitized_*` artifact + 人工确认（09）。

## 4. 涉及的数据表（完整见 08）

文献路径涉及的核心表（完整目标 schema 见 [08](08-data-and-contracts.md)；当前 22 表目标待 P7 按 run+series 修订）：`meta`、`sources`、`artifacts`、`artifact_source`、`parse_versions`、`parse_units`、`pages`、`chunks`、`chunks_fts`、`chunk_embeddings`、`evidence_span`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`、`tool_calls`、`human_reviews`。

## 5. 与 RAG/Runtime 的关系

- RAG（10）使用 parse_units/chunks 作检索单元；证据窗口从 evidence_span 取；混合检索 FTS5+FAISS。
- Runtime（03）经工具 `source.*`/`evidence.*` 访问；文献问答走 literature 子图；数值走 run store。
- 评测（07）只读导出的 claims/citations/receipts + sealed truth；不读运行时库。
