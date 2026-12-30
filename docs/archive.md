# 旧仓库归档说明

日期：2026-12-31  
定位：旧仓库 `E:\CO2PR` 只读归档；新开发、新文档与验收只在 `E:\CO2PR-Notebook` 进行。  
关联：[decisions.md](decisions.md)（D-001）、[sources.md](sources.md)、[README](../README.md)、[status.md](status.md)。

## 1. 归档位置与状态

- 旧仓库：`E:\CO2PR`，归档提交 `145b811`（2026-12-31）；**只读归档**，不删除、不改写、不在其上继续新功能或提交新实验。
- 新仓库：`E:\CO2PR-Notebook`，唯一开发与验收目标；只维护一套最终架构文档与一套 v0.1 代码。
- 原始 PDF 与 Zotero 保持原位：Zotero 库 `C:\Users\16976\Zotero\zotero.sqlite`（immutable 只读）与 `storage` 原件不移动、不改写、不删除。
- 旧仓库归档时工作树仍有 7 个未提交的历史修改（台账/进度/报告等）；本仓库只读引用、不清理、不提交、不改写，归档页所述 `145b811` 指其 HEAD。

## 2. 归档内容

旧仓库保留其历史工作，不在本仓库复制：旧代码与实验（`apps/`、`packages/`、`research/`、`evals/`、`contracts/`、`scripts/`）、686 篇筛选台账与报告（`docs/CO2PR-686-PDF-first/`、`docs/CO2PR-686-DOI-first/`）、原始数据（`data/raw/`，含 Weseler/PiperION 作者 TXT）、研究记录与方案（`docs/research/`）、旧架构/工具文档（`docs/architecture/`、`docs/tools/`）以及旧 MVP 实验工作树 `E:\CO2PR-MVP`。

![文献解析与证据链](architecture/diagrams/literature-evidence.png)

```mermaid
flowchart LR
  Z["Zotero：zotero.sqlite + storage 原件<br/>只读（immutable）"]
  subgraph OLD["旧仓库 E:/CO2PR（只读归档，提交 145b811）"]
    L["686 台账：mapping / screening / results"]
    R["data/raw：作者 TXT 等原始数据"]
    C["旧代码 / 实验 / 研究文档"]
  end
  subgraph NEW["新仓库 E:/CO2PR-Notebook（唯一开发目标）"]
    I["v0.1 语料导入与文献证据闭环"]
    D["最终架构 / 实现 / 决策文档"]
  end
  Z -->|只读 metadata 与原件路径| I
  L -->|只读导入 + SHA 校验| I
  R -.->|目标：run.ingest 导入| I
  C -.->|仅参考，不迁移代码与表结构| D
```

## 3. 新旧仓库关系

- 新仓库**不迁移**旧代码、旧表结构、旧 CLI 与旧实验数据库；只有一套 `co2pr_nb` 实现（v0.1）。
- 旧仓库资产仅以只读方式被引用：v0.1 导入使用 `zotero-mapping.csv`、`screening-review.csv`、`results.jsonl` 与 Zotero 只读库；作者 TXT 尚未入库，目标经 `run.ingest` 进入 `science_run/science_source/science_observation`。
- 旧仓库的 `run_store`、`forecasting` 等研究基础只作问题定义、特征与评价设计参考；旧结果属于历史证据，不是新仓库的验收结果，也不直接复用旧库。
- 旧仓库研究文档不作为回答证据；语料内文献才是证据来源。

## 4. 可参考/可迁移资产与许可边界

| 资产 | 在新仓库的用途 | 边界 |
| --- | --- | --- |
| `docs/CO2PR-686-PDF-first/zotero-mapping.csv` | 146 条 record ↔ Zotero item/attachment ↔ 本地 PDF 映射 | 只读；不修改旧台账 |
| `docs/CO2PR-686-PDF-first/screening-review.csv` | decision、reason、reading_scope | 只读；不重新改写筛选结论 |
| `docs/CO2PR-686-PDF-first/results.jsonl` | `pdf_sha256` 导入校验 | 只读；SHA 不符即失败，不跳过 |
| Zotero `zotero.sqlite` 与 `storage` PDF | metadata 只读、原件路径 + SHA 引用 | 只读；不写 Zotero、不复制 594.6 MB 原件 |
| `data/raw/weseler-18391326/` 作者 TXT | 目标 `run.ingest` 的原始运行数据 | 只读；当前未入库；原值/物理行/单位/缺失显式记录 |
| 686 台账、报告与研究记录 | 背景、筛选口径、问题定义参考 | 不作为回答证据或事实源 |
| 旧代码/实验/旧数据库 | 方法与评价设计参考 | 不直接复用；不作为新仓库验收 |

许可与使用边界：旧仓库及其中文献为非商业毕业设计资料，代码/脚本沿用其原有许可与归属；引用旧研究内容需注明为历史证据。原始 PDF 版权归各出版方/获取台账，不公开分发、不复制进 Git；Zotero 保持只读；不把整篇 PDF 外发模型；`data/`、`artifacts/`、评测数据与运行记录、`.env` 不入 Git（评测 runner 代码可入库）。

## 5. 当前状态（v0.1）

旧仓库保持 `145b811` 归档状态，未被本仓库修改；新仓库 v0.1 仅以只读方式使用 mapping/screening/results 与 Zotero；`data/raw` 作者 TXT 尚未导入。当前实现与差距见 [status.md](status.md)。
