# data/：本机数据目录

日期：2026-12-31  
定位：本机数据目录（`data/*` 不入 Git，仅本 README 入库）；存放项目 SQLite、上传副本、向量索引与 checkpoint，是“原件 + SQLite”事实源的本机落点。  
关联：[status.md](../docs/status.md)、[08 数据与契约](../docs/architecture/functional/08-data-and-contracts.md)、[sources.md](../docs/sources.md)、[decisions.md](../docs/decisions.md)。

## 1. 目录与事实边界

![数据与存储](../docs/architecture/diagrams/data.png)

```mermaid
flowchart TB
  subgraph DATA["data/（本机，Git 忽略）"]
    DB["notebook.sqlite<br/>事实源：sources / artifacts / parse_versions / ...<br/>sessions / claims / citations / receipts + FTS5"]
    SRC["sources/ 上传副本<br/>按 SHA-256 内容寻址"]
    FAISS["faiss/（目标，可重建）<br/>bge-m3 1024 维向量"]
    CK["langgraph-checkpoints.sqlite（目标）<br/>执行状态，thread_id=session_id"]
  end
  Z["Zotero 原件与 zotero.sqlite<br/>只读，不在 data/"]
  SEALED["evals/sealed（独立，不在 data/）<br/>真值/人工标注，运行时不可读"]
  Z -->|只读路径 + SHA-256| DB
  SRC -->|SHA-256| DB
  DB -->|chunks 向量化，可重建| FAISS
  CK -.->|非业务事实源| DB
```

- **事实源**：原件文件（SHA-256）+ `notebook.sqlite` 中的结构化记录（`sources`、`artifacts`、`parse_units`、`evidence_span`、`sessions`、`claims`、`citations`、`receipts`、`science_run/observation`、`output_artifacts` 等目标表）。
- **派生可重建**：FTS5、FAISS 向量、`pages`/`chunks`（随 `parse_version` 重建）、`chunk_embeddings`。
- **非事实源**：LangGraph checkpoint（执行状态）、LangSmith（观测/开发集）、Open Notebook 前端及其自带库、Flint 渲染结果。
- **隔离**：评测真值/人工标注只放独立 `evals/sealed/`，不在 `data/`，运行时/检索/模型不可读。

## 2. 目录内容（当前 v0.1 与目标）

| 路径 | 当前 v0.1（2026-12-31） | 目标 |
| --- | --- | --- |
| `notebook.sqlite` | 存在，约 32 MB；146 篇、3,035 页、13,398 chunks；11 张常规表 + FTS5 | 同一项目库，迁移到目标 22 表 |
| `notebook.sqlite-wal` / `-shm` | WAL 模式下的临时文件；正常关闭后可能消失 | 同左；备份时保持一致性 |
| `sources/<sha>.pdf` | 尚未有上传副本 | 仅上传/外部引入的 PDF 副本，按 SHA-256 命名；Zotero 导入不复制 |
| `faiss/` | 尚无 | bge-m3（1024 维）向量索引；可重建，不作为事实源 |
| `langgraph-checkpoints.sqlite` | 尚无 | LangGraph 检查点独立库；`thread_id=session_id`；非业务事实源 |
| Zotero 原件 | `C:\Users\16976\Zotero\storage\...`，只读，不在 `data/` | 同左；只读引用 + SHA-256 复核 |

当前 11 张常规表：`meta`、`sources`、`artifacts`、`parse_versions`、`pages`、`chunks`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`；另有 FTS5 虚拟表 `chunks_fts`（及其影子表）。

目标 22 表（[08 数据与契约](../docs/architecture/functional/08-data-and-contracts.md)）：`meta`、`sources`、`artifacts`、`artifact_source`、`parse_versions`、`parse_units`、`pages`、`chunks`、`chunks_fts`、`chunk_embeddings`、`evidence_span`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`、`tool_calls`、`human_reviews`、`science_run`、`science_source`、`science_observation`、`output_artifacts`。当前缺少 `artifact_source`、`parse_units`、`chunk_embeddings`、`evidence_span` 独立表、`tool_calls`、`human_reviews`、`science_*`、`output_artifacts`；`artifacts` 也缺 `kind/media_type/version/license/source_ref`。

## 3. 读写、备份与不删除规则

- **不手改**：不要用 SQLite 客户端直接改 `notebook.sqlite` 的内容；结构变更只走迁移脚本，写入只经导入/解析/问答工具。
- **不删除**：不要删除 `notebook.sqlite`、原件或回执；重建/迁移前先备份；重建脚本拒绝覆盖已有数据库。
- **备份**：先停止写入，用 SQLite backup API 或 `.backup` 生成一致快照（连同 `-wal` 状态），再执行迁移/重建；备份文件同样不入 Git。
- **原件不可变**：Zotero 原件与上传副本只读；路径/文件缺失时由 `verify` 显式报告（`source_file_missing`、`sha256_mismatch`），不得静默换源。
- **不入 Git**：`.gitignore` 规则为 `/data/*` 且 `!/data/README.md`；`data/` 下的 SQLite、副本、索引、checkpoint 均不提交。

## 4. 重建命令

**当前可用（v0.1）**：在仓库根目录执行 `scripts\rebuild_corpus.ps1`。脚本从旧仓库只读读取 mapping/screening/results 与 Zotero 只读库，调用 `import-zotero` 并写 `artifacts\import-report.json`；**若 `-Db` 已存在会直接报错**，因此需传新的数据库路径，核对后再人工备份并替换：

```powershell
cd E:\CO2PR-Notebook
powershell -ExecutionPolicy Bypass -File scripts\rebuild_corpus.ps1 -Db data\notebook.rebuilt.sqlite
```

**目标（当前无命令）**：

- `faiss/`：由 `chunks` 重新 embedding（bge-m3，1024 维）构建，可随时重建；模型/版本/维度与 `chunk_embeddings` 记录一致；不备份也可恢复。
- `langgraph-checkpoints.sqlite`：执行状态，可按会话重跑重建；不属于业务事实源，不参与证据链。
- `evals/sealed/`：独立封存真值/人工标注，不得从 `data/` 重建，也不写入 `data/`。

## 5. 边界

- 不放 sealed 真值/人工标注（在独立 `evals/sealed/`）；
- 不放 API Key、`.env` 或任何密钥（密钥只经环境变量/`.env`，不入 Git）；
- 不把整篇 PDF/SI 放进 Git；`data/*` 除本 README 外全部忽略；
- 不把派生索引（FTS5/FAISS/pages/chunks/checkpoint）当事实源；
- 不把 LangSmith/Open Notebook/Flint 的数据当事实源。

## 6. 当前状态（v0.1）

`data/` 当前只有 `notebook.sqlite`（约 32 MB，146 篇）与本 README；尚无 `sources/`、`faiss/` 与 `langgraph-checkpoints.sqlite`。上传副本、FAISS 与 checkpoint 均为最终目标，尚未实现。差距见 [status.md](../docs/status.md)。
