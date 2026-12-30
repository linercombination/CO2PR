# AGENTS.md — CO2PR Notebook 协作与证据规则

本文件适用于 `E:\CO2PR-Notebook`。旧仓库 `E:\CO2PR` 仅作归档，不在旧仓库上开展新功能开发。

## 目标与当前阶段

- 当前阶段：**文献证据问答 MVP**（类 NotebookLM）。只做“导入 → 解析 → 检索 → 带出处回答 → 回查”。
- 研究目标仍是 CO₂ 电还原稳定性表征与预测，但数值趋势/预测/条件比较工具与正式评测属于后续，不在本 MVP 中声称完成。
- 对外回答必须区分：作者报告结论、本项目推断、待验证假设；没有证据就写明证据不足或 UNKNOWN。

## 必须遵守的规则

1. **原始文献只读**：Zotero 原件、`E:\CO2PR` 旧仓库中的 PDF/台账不修改、不删除、不覆盖。导入时按 SHA-256 复核；读取 Zotero SQLite 必须使用只读/immutable 连接，禁止写入或直接改库。
2. **元数据有出处**：标题、作者、年份、期刊、DOI、摘要来自 Zotero 只读库 + 项目筛选台账。缺失就留空/UNKNOWN；DOI 只记录，不猜、不补造；若以后做 Crossref 核验，必须记录核验来源与时间，`asserted` 与 `verified` 分开。
3. **证据必须可回查**：回答中的每条 claim 都要绑定 `evidence_id`/citation；citation 必须能回查到 `chunk → parse_version → 原件 SHA-256 → 来源`。没有证据支持的 claim 只能进入 unsupported 或拒答。
4. **未命中 ≠ 不存在**：检索不到只说明当前索引/范围内没有命中，不能写成“文献没有报告”。扫描件、低文本页、只索引了正文等限制要在回答/UI 中可见。
5. **模型只归纳给定证据**：LLM 只能看到检索到的有限证据窗口；不得使用外部知识补全；不得把单次实验外推到所有体系；JSON/引用校验失败时回退为证据摘录并注明。
6. **不改写原文**：`quote` 必须是原文文本的精确子串；摘录展示可以折叠空白，但引用字段保留精确文本；核验时重算哈希并重读原文页。
7. **数据不入 Git**：`data/`、`artifacts/`、`.env`、API Key、PDF 原件与 SQLite 不提交；`docs/` 只记录来源、哈希、统计和结论。
8. **中文沟通，英文代码**：文档用中文；代码标识符/注释可用英文；保留原始英文题名与 DOI。

## 修改后的检查

- 改代码：运行 `python -m unittest discover -s tests -v`；涉及真实语料时再跑一次 `status`、`ask`、`trace`、`verify`。
- 改架构/数据表/引用契约：同步更新 `docs/architecture/overall.md`、对应的 `docs/architecture/functional/*.md` 与 `docs/decisions.md`；整体/功能图按 `scripts/draw_architectures.py` 重新生成。
- 新增语料或元数据来源：更新 `docs/sources.md`，记录来源、数量、校验方式与缺失项。
- 交付说明：写清改了什么、证据/文件位置、未解决问题与下一步；不把计划说成已完成。
