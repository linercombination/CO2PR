# AGENTS.md — CO2PR Notebook 协作与证据规则

本文件适用于 `E:\CO2PR-Notebook`。旧仓库 `E:\CO2PR` 仅作归档，不在旧仓库上继续新功能开发。

## 目标与最终架构

- 研究目标：科研智能体辅助的 CO₂ 电还原稳定性表征和时序预测；当前产品形态为文献证据问答 + 运行/时序预测。
- 最终技术栈：**Open Notebook 二开 UI → 我们的 FastAPI → LangGraph Runtime → 确定性工具/证据库**；**MinerU** 解析；**LangSmith** 观测/开发集评测 + **Ragas**；**View Artifact** 用 **Flint** 渲染；**SQLite + FTS5 + FAISS/文件系统** 混合存储；**DeepSeek** 只做 query planning/synthesis。
- 架构与实现文档：`docs/architecture/`（整体 + 功能 + 图）、`docs/implementation/`（最终实现表、复用/二开总表）、`docs/status.md`（当前实现与差距）、`docs/decisions.md`。
- 当前代码是 v0.1 文献证据闭环；文档描述最终目标；**不得把最终目标/规划写成已实现**，状态以 `docs/status.md` 为准。

## 必须遵守的规则

1. **原始文献只读**：Zotero 原件、旧仓库 PDF/台账不修改、不删除、不覆盖；Zotero SQLite 只读（immutable），禁止写入或直接改库。
2. **证据可回查**：每条 claim 必须绑定 `evidence_id`/citation；citation 回查 `evidence_span → chunk/parse_unit → parse_version → artifact SHA → source`；无有效证据只能 unsupported/abstain。
3. **模型只做受约束工作**：LLM 只可用于 query planning 与 evidence-grounded synthesis；不选证据、不读整库/真值、不算数值、不引用外部知识；失败/未配置时回退 evidence 摘录并注明。
4. **未命中不等于不存在**：零命中只说明当前范围/索引未命中；低文本/OCR/覆盖限制必须可见。
5. **数值与图表由确定性工具产出**：run.query/forecast/compare 等产出数据与 Views Artifact；LLM 只写 Flint chart_spec/注释；不得编造数值。
6. **评测隔离**：最终真值/人工标注只放本地 `evals/sealed`；运行时/检索/模型/LangSmith 数据集不可读；测试集只评不调参。
7. **Open Notebook/LangSmith 等不是事实源**：Open Notebook 只做 UI；LangSmith 只做观测/开发集实验；本地 SQLite + 原件 + 证据链/回执为事实源；LangGraph checkpoint 独立库。
8. **数据与秘密不入 Git**：`data/`、`artifacts/`、`evals/dev`、`evals/sealed`、`evals/runs`、`.env`、PDF/SQLite/API Key 不提交；`evals/runner/` 的评测代码入库（不含数据/真值）；PDF 不随仓库分发。
9. **文档同步**：改架构/数据表/接口/选型时同步更新 `docs/architecture/*`、`docs/implementation/*`、`docs/status.md`，并在 `docs/decisions.md` 记录；重新生成对应架构图（`scripts/draw_architectures.py`）。
10. **开源复用**：允许直接依赖/二开开源项目（MinerU、Open Notebook、LangGraph、LangSmith、Flint、bge-m3、Ragas 等），保留归属与许可证声明；不把开源代码/架构说成自己从零实现。

## 修改后的检查

- 代码：运行现有测试（`python -m unittest discover -s tests -v`）；涉及真实语料再跑 `status`、`ask`、`trace`、`verify`。
- 文档：相对链接检查；图与正文一致；状态标记与 `docs/status.md` 一致。
- 不使用分期/路线图式表述；只描述最终方案、当前实现、差距与验收条件。
