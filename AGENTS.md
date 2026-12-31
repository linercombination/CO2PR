# AGENTS.md — CO2PR Notebook 协作与证据规则

本文件适用于 `E:\CO2PR-Notebook`。

## 目标与最终架构

- 研究目标：科研智能体辅助的 CO₂ 电还原稳定性表征和时序预测；产品形态为文献证据问答 + 运行/时序预测。
- 最终技术栈：**Open Notebook 二开 UI → 我们的 FastAPI → LangGraph Runtime → 确定性工具/证据库**；**MinerU** 解析；**LangSmith** 观测/开发集评测 + **Ragas**；**View Artifact** 用 **Flint** 渲染；**SQLite + FTS5 + FAISS/文件系统** 混合存储；**DeepSeek** 只做 query planning/synthesis。
- 架构与实现文档：`docs/architecture/`（整体 + 功能 + 图）、`docs/implementation/`（最终实现表、复用/二开总表）、`docs/acceptance.md`（最终验收与风险）、`docs/phased-acceptance.md`（阶段实施、人工验收与进度 checkbox）、`docs/api-contract.md`（HTTP v1 接口、鉴权、错误与每个接口的使用案例）、`docs/decisions.md`。
- 文档描述**最终目标实现与契约**，作为开发、评审与验收的依据。
- **实施优先级（非进度）**：首期先交付 NotebookLM 类文献证据问答（P0–P6），时序预测与 View Artifact 后置（P7–P8）；最终架构、后置模块与最终验收条件不删除。阶段细则与进度只维护在 `docs/phased-acceptance.md`。

## 必须遵守的规则

1. **原始文献只读**：Zotero 原件、导入台账与原件不修改、不删除、不覆盖；Zotero SQLite 只读（immutable），禁止写入或直接改库。
2. **证据可回查**：每条 claim 必须绑定 `evidence_id`/citation；citation 回查 `evidence_span → chunk/parse_unit → parse_version → artifact SHA → source`；无有效证据只能 unsupported/abstain。
3. **模型只做受约束工作**：LLM 只可用于 query planning 与 evidence-grounded synthesis；不选证据、不读整库/真值、不算数值、不引用外部知识；失败/未配置时回退 evidence 摘录并注明。
4. **未命中不等于不存在**：零命中只说明当前范围/索引未命中；低文本/OCR/覆盖限制必须可见。
5. **数值与图表由确定性工具产出**：`run.query`/`forecast.*`/`compare.*` 等产出数据与 View Artifact；LLM 对 Flint `chart_spec` 只可建议配色与非事实性注释；不得编造数值。
6. **评测隔离**：最终真值/人工标注只放本地 `evals/sealed`；运行时/检索/模型/LangSmith 数据集不可读；测试集只评不调参。
7. **Open Notebook/LangSmith 等不是事实源**：Open Notebook 只做 UI；LangSmith 只做观测/开发集实验；本地 SQLite + 原件 + 证据链/回执为事实源；LangGraph checkpoint 独立库。
8. **数据与秘密不入 Git**：`data/`、`artifacts/`（仅各目录的 README.md 说明文件例外）、私有验收附件、`evals/dev`、`evals/sealed`、`evals/runs`、`.env`、PDF/SQLite/API Key 不提交；`evals/runner/` 的评测代码入库（不含数据/真值）；PDF 不随仓库分发。
9. **文档同步**：改架构/数据表/接口/选型时同步更新 `docs/architecture/*`、`docs/implementation/*`、`docs/decisions.md` 与 `docs/acceptance.md`，并视影响更新 `docs/phased-acceptance.md`；接口变更还必须同步 `docs/api-contract.md`、Pydantic/OpenAPI 模型与每个接口的使用案例。在同一提交更新对应架构图（可编辑源 `docs/architecture/diagrams/co2pr-architecture.drawio`，导出 PNG 放入同目录）。
10. **开源复用**：允许直接依赖/二开开源项目（MinerU、Open Notebook、LangGraph、LangSmith、Flint、bge-m3、Ragas 等），保留归属与许可证声明；不把开源代码/架构说成自己从零实现。
11. **文档定位**：除 `docs/phased-acceptance.md` 的阶段实施与验收计划外，指导文档只描述最终目标、实现契约、开发约束与验收条件，不写进度或完成状态；交付优先级可在入口/索引中概述并指向阶段验收，不复制阶段细则。
12. **阶段验收与进度**：`docs/phased-acceptance.md` 必须随实际进展动态更新。每个阶段在该文档第 3 节都有独立 checkbox；仅当该阶段自动化验收全部通过、强制人工验收签字、验收记录归档后，才可勾选并登记日期与验收记录编号。不得预勾选，不得以演示或口头结论替代。未通过阶段不得进入下一阶段；阶段重开时取消勾选并保留历史记录。

## 修改后的检查

- 代码：运行测试（`python -m unittest discover -s tests -v`）；涉及真实语料再跑 `ask`、`trace`、`verify`。
- 文档：执行 `python docs/check_contracts.py` 并按 `docs/review-matrix.md` 核对受影响项；相对链接检查；图与正文一致；表名/字段/接口/术语与功能文档一致；验收条件与 `docs/acceptance.md` 一致；接口与 `docs/api-contract.md`/OpenAPI 一致且每个接口有使用案例；阶段推进/重开时更新 `docs/phased-acceptance.md` 的 checkbox 与验收记录，核对人工门与证据。
- 除 `docs/phased-acceptance.md` 的阶段实施与验收计划外，指导文档不使用分期/路线图式表述；只描述最终方案、契约、开发约束与验收条件，交付优先级可在入口/索引中概述并指向阶段验收。
