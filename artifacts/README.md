# artifacts/：本地生成物、报告与导出

日期：2026-12-31  
定位：本机运行证据与生成物目录（导入报告、日志、截图、导出、辅助脚本）；`artifacts/*` 不入 Git（仅本 README 入库），**不是事实源**。  
关联：[status.md](../docs/status.md)、[09 View Artifact](../docs/architecture/functional/09-view-artifacts.md)、[06 寻踪、回执与核验](../docs/architecture/functional/06-provenance-receipts.md)、[data/README.md](../data/README.md)、[decisions.md](../docs/decisions.md)。

## 1. 定位

- 本目录保存**本机生成或导入的中间证据**：全量导入报告/失败明细、服务日志、工作台截图、审计/检查脚本，以及目标实现中的会话/评测导出与 View Artifact 导出文件（PNG/SVG/CSV/JSON）。
- **不是事实源**：事实源是原件 + `data/notebook.sqlite` 的结构化记录与回执；本目录内容可重新生成或只是查看副本，不作为回答证据，也不作为验收依据。
- 与 View Artifact 的 `output_artifacts` 表区分：`output_artifacts` 是数据库中的权威工件记录；本目录只承接导出的文件与本地日志。

![View Artifact 与导出链路](../docs/architecture/diagrams/artifacts.png)

```mermaid
flowchart LR
  SRC["导入 / 解析 / 问答 / 审计脚本"] --> ART["artifacts/（本机，Git 忽略）<br/>import-report.json · import.log · server.log<br/>workspace.png · 本地导出与辅助脚本"]
  EXP["目标：View Artifact 导出<br/>PNG/SVG/CSV/JSON + provenance/data_hash"] --> ART
  ART --> USER["研究者查看 / 报告 / 论文附图（非权威）"]
  ART -.->|不是事实源| FACT[("原件 + data/notebook.sqlite<br/>事实源 / 回执 / 证据链")]
  SEALED["evals/sealed<br/>真值 / 人工标注（独立）"] -.->|不进入| ART
```

## 2. 当前内容（v0.1，2026-12-31）

| 文件 | 用途 | 说明 |
| --- | --- | --- |
| `import-report.json`、`import.log` | 全量导入统计与失败明细 | 由导入/重建脚本生成，可重新生成；不是事实源 |
| `server.log` | 临时单页 Web 服务日志 | 本机运行日志 |
| `workspace.png` | 临时单页 Web 工作台截图 | 展示用，非权威 |
| `check_links.py` | 文档相对链接检查 | 输出 checked/broken 列表；只读检查 |
| `audit_modules.py` | 按主题（解析/OCR/IE、agent/runtime、RAG、评测）检索语料标题/摘要，做模块选型调研 | 只读查询，供参考 |
| `audit_storage.py`、`audit_storage2.py` | 核对当前表/列/行数与 artifacts 的 storage/role 分布 | 只读审计 |
| `audit_ts2.py`、`audit_ts_literature.py` | 时序基础模型/相关文献关键词扫描与盘点 | 只读审计，辅助选题/复用调研 |
| `check_sources.py` | 抽查 DOI ↔ source 映射与 686 台账记录 | 只读核对 |
| `final_check.py` | 对本地 `127.0.0.1:8765` 服务做状态/提问/verify 冒烟检查 | 需先启动 `serve` |

目标新增（尚未实现）：会话/回执导出、评测报告、View Artifact 导出（PNG/SVG/CSV/JSON，带 `provenance`/`data_hash`/`tool`/`run_ids`/`params`/`flint_version`）、数字化原图与校准记录。

## 3. 规则

- **不入 Git**：`.gitignore` 为 `/artifacts/*` 且 `!/artifacts/README.md`；报告、日志、截图、导出与本地脚本都不提交。
- **不删除现有文件**：`import-report.json`、`import.log`、`server.log`、`workspace.png` 与现有审计脚本保留，供复查；重跑覆盖前先备份。
- **导出带 provenance（目标）**：任何会话/评测/图表/表格导出必须带 `provenance` 与 `data_hash`（及工具/参数/版本），否则不视为可引用导出；归档/复核以 `output_artifacts` 与 `receipts` 为准。
- **不放敏感/越界内容**：不放 sealed 真值/人工标注（独立 `evals/sealed/`）、不放 API Key、不放整篇 PDF/SI；不把原始文献复制进本目录。
- **与原始文献分离**：本目录不是原件存储；Zotero 原件只读引用，上传原件归 `data/sources/<sha>.pdf`。

## 4. 当前状态（v0.1）

当前包含导入报告/日志、服务日志、工作台截图、文档链接检查与若干只读审计脚本；尚无 View Artifact/Flint 导出、正式评测报告或数字化产物。现状与差距见 [status.md](../docs/status.md)。
