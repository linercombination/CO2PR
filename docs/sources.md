# 语料与来源

日期：2026-12-31  
定位：当前 v0.1 语料快照（146 篇 Zotero 已核验正文）与来源、metadata、解析质量、许可边界说明；最终语料在正文之外扩展 SI、源表与图（见 [02](architecture/functional/02-literature-evidence.md)）。  
关联：[status.md](status.md)、[02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)、[08 数据与契约](architecture/functional/08-data-and-contracts.md)、[decisions.md](decisions.md)、[archive.md](archive.md)、[data/README.md](../data/README.md)。

## 1. 语料概况

当前语料是 Zotero 中 146 条 `CO2PR` 保留文献（`core/topic/method/background`）的**已核验正文 PDF**；SI、XLSX 源表与图内曲线尚未入库。下列数值来自 `data/notebook.sqlite` 与 `artifacts/import-report.json`（2026-12-31 快照）。

| 指标 | 数值 |
| --- | ---: |
| 文献（sources） | 146 |
| 原件 PDF（artifacts，role=main） | 146 |
| 原件总大小 | 594.6 MB |
| SHA-256 校验 | 146 / 146 与 `results.jsonl` 的 `pdf_sha256` 一致 |
| 重复 SHA / 缺失文件 / 解析失败 | 0 / 0 / 0 |
| 解析状态 | 135 ok · 11 partial（含低文本页）· 0 failed |
| 页数 | 3,035 |
| 检索块（chunks，已跳过参考文献） | 13,398 |
| decision 分布 | core 38 · topic 17 · method 78 · background 13 |
| 项目库 | `data/notebook.sqlite`，约 32 MB（本机，不入 Git） |

![文献解析与证据链](architecture/diagrams/literature-evidence.png)

```mermaid
flowchart LR
  Z["Zotero 只读库 + mapping / screening / results"] --> S["sources：146 篇<br/>标题/作者/年份/期刊 146 · DOI 125 · 摘要 144"]
  P["Zotero 原件 PDF：146 篇<br/>zotero_path 只读 · SHA-256 146/146"] --> A["artifacts：146 个<br/>role=main · sha256 · size_bytes · storage_uri"]
  S --> A
  A --> PV["parse_versions：Poppler 页文本<br/>135 ok + 11 partial · 0 failed"]
  PV --> PG["pages：3,035 页"]
  PV --> CH["chunks：13,398 块<br/>跳过参考文献"]
  CH --> FTS["chunks_fts：BM25 检索"]
  U["上传 PDF → data/sources/ 副本"] -.->|上传副本| A
  SI["SI / 源表 / 图（目标）<br/>role=si/source_data/figure"] -.->|MinerU 解析| A
  W["Weseler / PiperION 作者 TXT<br/>旧仓库 data/raw（只读，未入库）"] -.->|目标 run.ingest| RUN["science_run / science_observation（目标）"]
```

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

无 DOI 的 21 篇：`F0561, F0562, F0563, F0566, F0604, F0606, F0620, F0645, F0647, F0648, F0649, F0652, F0657, F0660, F0671, F0674, F0678, F0679, F0680, F0681, F0682`。这些多为方法/背景类文献（含预印本、会议、工具类条目）；本仓库不根据题名、作者或年份猜测 DOI。

## 3. 来源与读取方式

- **原始 PDF（Zotero 原件）**：本机 Zotero 存储 `C:\Users\16976\Zotero\storage\...`，由旧仓库台账 `docs/CO2PR-686-PDF-first/zotero-mapping.csv` 的 `zotero_item_key` / `zotero_attachment_key` / `zotero_local_file` 定位；数据库记录绝对路径与 SHA-256（`storage_kind=zotero_path`），不复制、不修改；导入时以 `results.jsonl` 的 `pdf_sha256` 核对，`verify` 时重算。
- **Metadata（Zotero）**：`zotero.sqlite` 以 `mode=ro&immutable=1` 只读打开；读取 title、creators、date、publicationTitle、DOI、abstractNote、url、itemType、tags；Zotero 库本身不被写入。
- **筛选台账**：旧仓库 `E:\CO2PR\docs\CO2PR-686-PDF-first\screening-review.csv`（`reason`、`reading_scope`）、`zotero-mapping.csv`（`decision` 等）、`results.jsonl`（预期 `pdf_sha256`）；只读引用。
- **上传副本**：通过 Web/CLI 上传的 PDF 复制到 `data/sources/<sha>.pdf`，按 SHA-256 内容寻址；Zotero 导入的正文不复制到 `data/`。
- **SI / 源表 / 图（目标）**：以 artifact 登记，`role=si/source_data/figure`，各自记录 SHA-256、来源、版本、许可与解析版本；可独立索引/过滤，不继承正文许可，不混入正文索引冒充作者报告值。

## 4. SI、源表与作者数据（当前未入库）

- **作者原始运行数据**：本机旧仓库 `E:\CO2PR\data\raw\weseler-18391326\` 下有 `FE_PiperION.txt`、`Pot_PiperION.txt`、`ProcParam_PiperION.txt`（3 个 Weseler/PiperION 作者 TXT），只读；当前**尚未入库**。目标是经 `run.ingest` 写入 `science_run/science_source/science_observation`，保留原值、物理行、单位与缺失标记，供 `run.query(as-of, delay)`、基线与零样本时序模型使用，详见 [05 数值分析](architecture/functional/05-numeric-analysis.md)。
- **领域参考文献**：语料 F0184、F0110、F0030 是 EIS/DRT 领域参考（无公开代码）；F0588（电池退化）与 F0664（航空 RUL）有代码，但只作方法参考，**不可直接迁移为 CO₂RR 结论**；本仓库也不做 CO₂RR 预训练时序模型或 RUL/失稳风险预测（见 [roadmap.md](roadmap.md)）。
- **SI 与图表**：尚未导入；目标用 MinerU 解析表格/图注/公式与 OCR，表格单元/图注独立成块；图表原图以 `role=figure` 登记，曲线数字化另做 `digitized_*` artifact 并人工确认，不当作原始观测。

## 5. 解析质量与已知缺口

当前解析为 **Poppler 页文本**（`pdftotext -enc UTF-8`，读取顺序）并按段落切块，未做 OCR；11 篇含低文本页（`status=partial`），低文本页已标记、检索可能不完整：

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

其他限制：

- 只解析正文 PDF；未纳入 SI、XLSX 源表与图内曲线；
- 引用为页/chunk 级，无 bbox、表格单元、图注/公式锚点；
- 参考文献块按启发式跳过（可能误删少量正文），最终保留 13,398 块；
- 中文提问依赖领域别名/缩写表；当前检索只有 FTS5/BM25 与确定性重排。

**最终方案**：MinerU 主解析产出 `parse_units`（section/paragraph/table/table_cell/figure_caption/equation/bbox/page/section_path），覆盖正文、SI、表格、图注与 OCR；Poppler 保留为回退/基线/校验；重解析只新增 `parse_versions`，不删除旧版本与旧引用。OCR/低文本页在引用与答案中给出 warning 与可信上限。

## 6. 许可与使用边界

- 本项目为非商业毕业设计；开源依赖与二开按各自许可证保留归属与声明（Open Notebook MIT、Flint MIT、LangGraph MIT、MinerU Apache 2.0 + 附加条款、bge-m3 MIT、Ragas Apache-2.0 等）；LangSmith 按服务条款使用。见 [module-reuse-matrix](implementation/module-reuse-matrix.md)。
- 原始 PDF 的版权/许可以各出版方与项目获取台账为准；本仓库**不公开分发 PDF、不重新发布全文**，仅在本机进行文本索引与证据问答；PDF 不入 Git，`data/` 与 `artifacts/` 不入 Git。
- Zotero 只读：不修改 `zotero.sqlite`、不改原件、不自动写回标签/笔记；如未来需要写回，只经 Zotero CLI/MCP，且属于可选扩展。
- 不把整篇 PDF/SI 发给模型或 LangSmith：模型只接收问题与限定的证据窗口（6–8 条/约 4–6k tokens）；sealed 真值不上传运行时可见存储。
- 导入的 146 篇为项目筛选台账中的保留文献（core/topic/method/background）；不含 exclude/pending。metadata 缺失留空，不猜 DOI/作者/单位。

## 7. 复现命令（当前 v0.1）

在 `E:\CO2PR-Notebook` 根目录执行；当前 v0.1 需要 Python 3.11+ 与 Poppler 的 `pdfinfo` / `pdftotext`：

```powershell
cd E:\CO2PR-Notebook
python -m co2pr_nb status --db data\notebook.sqlite
python -m co2pr_nb list --db data\notebook.sqlite --decision core --limit 10
python -m co2pr_nb ask --db data\notebook.sqlite "MEA 制 CO 的稳定性受哪些因素影响？" --scope core
python -m co2pr_nb trace --db data\notebook.sqlite --session <session_id>
python -m co2pr_nb verify --db data\notebook.sqlite --session <session_id>
python -m co2pr_nb serve --db data\notebook.sqlite --port 8765
python -m unittest discover -s tests -v
```

- `ask` 可用 `--mode auto|evidence|llm`、`--scope all|core|topic|method|background|source:<id>`、`--json`；`trace`/`verify` 的 `<session_id>` 来自 `ask` 的输出。
- **全量重建**：`scripts\rebuild_corpus.ps1` 当前可用，读取旧仓库 mapping/screening/results 与 Zotero 只读库，调用 `import-zotero` 并写 `artifacts\import-report.json`；脚本**拒绝覆盖已有数据库**，需传新的 `-Db` 路径，核对后再人工替换：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\rebuild_corpus.ps1 -Db data\notebook.rebuilt.sqlite
```

FAISS 向量与 LangGraph checkpoint 的重建属于最终目标实现，当前没有对应命令。

## 8. 当前状态（v0.1）

已实现：146 篇正文导入与 SHA 校验、Zotero 只读 metadata、Poppler 页文本/分块/FTS5、证据摘录与可选 DeepSeek、trace/verify、CLI 与临时单页 Web、7 个单测通过。未实现：SI/源表/图入库、MinerU/`parse_units`/OCR、`evidence_span` 独立表、混合 RAG、作者 TXT 的 run store 导入。差距与验收以 [status.md](status.md) 为准。

## 9. 关联

- [status.md](status.md)：当前实现与目标差距、验收、风险；
- [02 文献解析、存储与证据](architecture/functional/02-literature-evidence.md)：导入、MinerU 解析、证据链；
- [08 数据与契约](architecture/functional/08-data-and-contracts.md)：目标表与存储边界；
- [archive.md](archive.md)：旧仓库只读归档与可参考资产；
- [data/README.md](../data/README.md)：本机数据目录与重建/备份规则。
