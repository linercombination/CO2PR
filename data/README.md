# data/：本机数据目录

日期：2026-12-31  
定位：本机数据目录（`data/*` 不入 Git，仅本 README 入库）；存放项目 SQLite、上传副本、向量索引与 checkpoint，是“原件 + SQLite”事实源的本机落点。  
关联：[08 数据与契约](../docs/architecture/functional/08-data-and-contracts.md)、[sources.md](../docs/sources.md)、[decisions.md](../docs/decisions.md)、[验收与风险](../docs/acceptance.md)。

## 1. 目录与事实边界

![数据与存储](../docs/architecture/diagrams/data.png)

```mermaid
flowchart TB
  subgraph DATA["data/（本机，Git 忽略）"]
    DB["notebook.sqlite<br/>事实源：sources / artifacts / parse_versions / ...<br/>sessions / claims / citations / receipts + FTS5"]
    SRC["sources/ 上传副本<br/>按 SHA-256 内容寻址"]
    FAISS["faiss/（可重建）<br/>bge-m3 1024 维向量"]
    CK["langgraph-checkpoints.sqlite<br/>执行状态，thread_id=session_id"]
  end
  Z["Zotero 原件与 zotero.sqlite<br/>只读，不在 data/"]
  SEALED["evals/sealed（独立，不在 data/）<br/>真值/人工标注，运行时不可读"]
  Z -->|只读路径 + SHA-256| DB
  SRC -->|SHA-256| DB
  DB -->|chunks 向量化，可重建| FAISS
  CK -.->|非业务事实源| DB
```

- **事实源**：原件文件（SHA-256）+ `notebook.sqlite` 中的结构化记录（`sources`、`artifacts`、`parse_units`、`evidence_span`、`sessions`、`claims`、`citations`、`receipts`、`science_run/observation`、`output_artifacts` 等）。
- **派生可重建**：FTS5、FAISS 向量、`pages`/`chunks`（随 `parse_version` 重建）、`chunk_embeddings`。
- **非事实源**：LangGraph checkpoint（执行状态）、LangSmith（观测/开发集）、Open Notebook 前端及其自带库、Flint 渲染结果。
- **隔离**：评测真值/人工标注只放独立 `evals/sealed/`，不在 `data/`，运行时/检索/模型不可读。

## 2. 目录规划（最终布局）

| 路径 | 内容 | 说明 |
| --- | --- | --- |
| `notebook.sqlite` | 项目库（SQLite WAL）：首期 18 张文献/共享表（含 FTS5 虚表）；P7 后加入数值表 | 文献、解析、证据、会话、回执；运行观测、输出工件后置 P7；终态表数按 P7 数据契约更新 |
| `notebook.sqlite-wal` / `-shm` | WAL 临时文件 | 正常关闭后可能消失；备份时保持一致性 |
| `sources/<sha>.pdf` | 上传/外部引入的 PDF 副本 | 按 SHA-256 命名；Zotero 导入不复制 |
| `faiss/` | bge-m3（1024 维）向量索引 | 可重建，不作为事实源 |
| `langgraph-checkpoints.sqlite` | LangGraph 检查点独立库 | `thread_id=session_id`；非业务事实源 |
| `backups/<UTC>/` | 迁移/维护前备份 | 不入 Git；与 `evals/sealed/` 分别备份 |
| Zotero 原件 | 只读引用，不在 `data/` | 只读路径 + SHA-256 复核 |

目标数据表（[08 数据与契约](../docs/architecture/functional/08-data-and-contracts.md)）：`meta`、`sources`、`artifacts`、`artifact_source`、`parse_versions`、`parse_units`、`pages`、`chunks`、`chunks_fts`、`chunk_embeddings`、`evidence_span`、`sessions`、`claims`、`citations`、`retrieval_log`、`receipts`、`tool_calls`、`human_reviews`、`science_run`、`science_source`、`science_observation`、`output_artifacts`。

首期（P0–P6）只建前 18 张文献/共享表（`meta` 至 `human_reviews`，含 `chunks_fts`）。`science_run`、`science_source`、`science_observation`、`output_artifacts` 以及按 run+series 冻结新增的 `science_series` 等数值表在 P7 迁移；终态表数与 08/验收条件 6 在 P7 同步更新。

## 3. 读写、备份与不删除规则

- **不手改**：不要用 SQLite 客户端直接改 `notebook.sqlite` 的内容；结构变更只走迁移脚本，写入只经导入/解析/问答工具。
- **不删除**：不要删除 `notebook.sqlite`、原件或回执；重建/迁移前先备份；重建脚本拒绝覆盖已有数据库。
- **备份**：先停止写入，用 SQLite backup API 或 `.backup` 生成一致快照（连同 `-wal` 状态），再执行迁移/重建；备份文件同样不入 Git。
- **原件不可变**：Zotero 原件与上传副本只读；路径/文件缺失时由 `verify` 显式报告（`source_file_missing`、`sha256_mismatch`），不得静默换源。
- **不入 Git**：`.gitignore` 规则为 `/data/*` 且 `!/data/README.md`；`data/` 下的 SQLite、副本、索引、checkpoint 均不提交。

## 4. 重建与迁移

### 4.1 语料重建

在仓库根目录执行 `scripts\rebuild_corpus.ps1`。脚本只读读取本机台账 mapping/screening/results 与 Zotero 只读库，调用 `import-zotero` 并写 `artifacts\import-report.json`；**若 `-Db` 已存在会直接报错**，因此需传新的数据库路径，核对后再人工备份并替换：

```powershell
cd E:\CO2PR-Notebook
powershell -ExecutionPolicy Bypass -File scripts\rebuild_corpus.ps1 -Db data\notebook.rebuilt.sqlite
```

### 4.2 索引重建与校验

索引重建命令与回执契约见 [08 §5](../docs/architecture/functional/08-data-and-contracts.md)：`index rebuild --fts/--dense` 与 `index verify`；重建期间保留旧索引，校验通过后原子切换。

### 4.3 其他

- `faiss/`：由 `chunks` 重新 embedding（bge-m3，1024 维）构建，可随时重建；模型/版本/维度与 `chunk_embeddings` 记录一致；不备份也可恢复。
- `langgraph-checkpoints.sqlite`：执行状态，可按会话重跑重建；不属于业务事实源，不参与证据链。
- `evals/sealed/`：独立封存真值/人工标注，不得从 `data/` 重建，也不写入 `data/`。
- 迁移/备份/回滚与一致性校验流程见 [08 §8](../docs/architecture/functional/08-data-and-contracts.md)。

## 5. 边界

- 不放 sealed 真值/人工标注（在独立 `evals/sealed/`）；
- 不放 API Key、`.env` 或任何密钥（密钥只经环境变量/`.env`，不入 Git）；
- 不把整篇 PDF/SI 放进 Git；`data/*` 除本 README 外全部忽略；
- 不把派生索引（FTS5/FAISS/pages/chunks/checkpoint）当事实源；
- 不把 LangSmith/Open Notebook/Flint 的数据当事实源。
