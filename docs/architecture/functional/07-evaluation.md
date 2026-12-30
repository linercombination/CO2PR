# 功能架构 07：独立评测与封存真值

日期：2026-12-31  
定位：**最终目标方案**（开发集迭代 + 本地封存测试）。当前 v0.1 只有 7 个单元测试与手工 verify，尚无冻结评测集、LangSmith 实验、Ragas 或 sealed runner；已实现与差距见 [../../status.md](../../status.md)。  
关联：[整体架构](../overall.md)、[02 文献解析、存储与证据](02-literature-evidence.md)、[03 Runtime 与会话](03-runtime-session.md)、[05 数值分析](05-numeric-analysis.md)、[06 寻踪、回执与核验](06-provenance-receipts.md)、[08 数据与契约](08-data-and-contracts.md)、[10 RAG 最终方案](10-rag-pipeline.md)、[最终模块实现表](../../implementation/final-module-implementation.md)。

## 1. 目标与原则

独立评测回答三个问题：系统是否**有据**、是否**敢弃答**、是否**可复现**。评测不把系统展示当作验证，也不使用测试反馈反向调参；最终结论以本地封存真值、固定样本和固定配置为准。

### 1.1 评什么

| 对象 | 关注点 | 主要指标 |
| --- | --- | --- |
| 检索与证据 | 混合检索、重排、扩窗是否把必引证据带进最终上下文；跨篇是否每篇有据 | Recall@k、MRR、nDCG、context precision/recall、每篇覆盖、必引证据召回 |
| 答案与引用 | claim 是否被所引原文支持；无效引用是否被拦截；无据是否弃答；是否越范围/过度概括 | citation support precision/recall、quote/verify 通过率、无效引用率、答案要点正确率、Ragas faithfulness、abstain 正确率、scope、过度概括率 |
| 系统与执行 | 每个结果能否回查证据链与回执；耗时、成本、回退是否可解释 | trace 完整性、延迟 P50/P95、成本、verify 通过率、回退率、失败率 |
| 数值/时序 | 预测是否优于简单基线；是否泄漏未来；条件比较是否正确且不越界 | MAE/RMSE/MAPE/sMAPE、pinball、区间 coverage、baseline lift、as-of/delay 泄漏检查、compare 正确性 |
| 对照/消融 | 增益是否来自所选组件而非偶然 | hybrid vs BM25、rerank on/off、evidence vs LLM、TSFM vs 基线；配对差值 |

不评：作者结论的科学真伪、DOI 的权威性、生成文笔；不把“未命中”判为“文献不存在”；不把 146 篇语料上的结果外推为普适最优。

### 1.2 原则

1. **开发集与封存集分离**：`evals/dev` 用于分析、对照和迭代；`evals/sealed` 只用于最终评价。两者字段同构、版本独立，按论文/主题分组隔离。
2. **测试集只评不调参**：封存集不参与提示词、检索参数、重排权重、阈值、模型或基线的选择；最终候选冻结后，封存集只跑一次正式评测。
3. **本地真值权威**：真值、人工标注、冻结哈希、评测报告与回执保存在本地受保护存储；LangSmith 只做 trace 与开发集 experiments，不是事实源；本地 `receipts`、evidence chain 与评测报告才是权威。
4. **运行时不可读真值**：Runtime、检索、索引、模型、LangSmith 数据集均不能读取 `evals/sealed`；sealed 的问题、答案要点、必引证据不得进入 prompt、FTS5/FAISS、缓存或任何上传。
5. **失败显式**：每个指标同时给出分子、分母、样本数与失败清单；未命中、低文本、OCR、模型失败、回退、超时都单独分类，不用平均值掩盖。
6. **LLM-as-judge 仅辅助**：语义类判断（引用支持、要点覆盖、过度概括）可用 judge，但必须记录 judge 模型与 prompt 版本，并经分层人工抽查；确定性检查（哈希、verify、trace、abstain 状态、scope、泄漏）优先用代码。
7. **可复现**：固定数据集哈希、DB 快照、解析/模型/prompt/规则/索引版本、参数与随机种子；同一配置重跑应得到可比结果。

## 2. 评测架构图

![评测与封存真值](../diagrams/evaluation.png)

```mermaid
flowchart TB
  subgraph DEV["开发集（可迭代）"]
    D["evals/dev<br/>问题 · 标注 · manifest hash"]
    C["候选系统<br/>FastAPI + LangGraph（固定配置）"]
    LS["LangSmith<br/>trace · experiments（仅 dev）"]
    RG["Ragas<br/>faithfulness · context precision/recall"]
    EV["自定义 evaluator<br/>citation support · abstain · scope · trace · verify"]
    DEC["分析、对照与改进<br/>只改 dev 可见的实现/配置"]
    D --> C
    C --> LS
    C --> RG
    C --> EV
    LS --> DEC
    RG --> DEC
    EV --> DEC
    DEC -. "允许再次迭代 dev" .-> C
  end
  subgraph SEAL["封存测试（本地、只评一次）"]
    S["evals/sealed<br/>问题 · 真值 · 标注 · manifest hash<br/>运行时不可读"]
    EX["候选结果导出<br/>artifacts/evals/exports/<run_id>/"]
    RUN["本地 sealed runner<br/>关闭 LangSmith 上传 · 固定 judge/版本"]
    REP["report.json · failures.jsonl · receipt.json<br/>evals/runs/<run_id>/"]
    S --> RUN
    EX --> RUN
    RUN --> REP
  end
  C --> EX
  DEC -. "候选冻结后才运行" .-> RUN
  REP --> FIN["论文/答辩中的最终结论"]
```

图的边界：上半区只接触开发集与 LangSmith；下半区只在本地读封存真值。候选结果从运行时向评测侧单向导出，评测不写运行时库，也不把真值写回任何可见位置。

## 3. 数据与隔离

### 3.1 目录与归属

```text
evals/
├── dev/
│   ├── qa.jsonl              # 开发集问题、类别、scope、期望模式
│   ├── labels.jsonl          # 要点、必引证据、可接受引用、禁止结论、abstain 标签
│   ├── numeric_tasks.jsonl   # 开发集数值任务（as-of/delay/窗口/模型/基线）
│   └── manifest.json         # 版本、文件哈希、条数、冻结时间
├── sealed/
│   ├── qa.jsonl
│   ├── labels.jsonl
│   ├── numeric_tasks.jsonl
│   ├── truth/                # 封存真值/留出窗口（仅 runner 可读）
│   ├── annotations/          # 标注者、复核、裁决记录
│   └── manifest.json         # 冻结哈希、只读标记、访问记录
├── runner/                   # 本地 sealed runner 与 evaluator 代码（入库）
└── runs/<run_id>/            # 本地运行报告、失败清单、回执（不入 Git）
```

- `evals/dev`、`evals/sealed`、`evals/runs` 均不入 Git、不放入 `data/notebook.sqlite`；目录与文件权限由部署环境控制。
- 候选运行结果导出到 `artifacts/evals/exports/<run_id>/`（可以是多个分片 JSONL + manifest）；与 `evals/` 分离，导出内容只含候选侧数据。
- sealed 只在本地 runner 进程中读取；Runtime、FastAPI 业务进程、检索、LangSmith 客户端均不配置 sealed 路径。

### 3.2 字段与标注格式

问题集 `qa.jsonl`（每题一行）：

| 字段 | 说明 |
| --- | --- |
| `qid` | 稳定题号（如 `dev-001`、`sealed-017`）；评测报告只引用题号 |
| `split` | `dev` 或 `sealed` |
| `category` | `single_fact` / `mechanism` / `cross_paper` / `numeric_constraint` / `no_evidence` / `low_text_ocr` / `table_figure_si` |
| `question` | 原始问题（保留原始语言） |
| `language` | `zh` / `en` |
| `scope` | `all` / `core` / `topic` / `method` / `background` / `source:<id>` |
| `mode` | `evidence` 或 `llm`；同一题可分别跑两种模式并配对报告 |
| `filters` | 期望的 role/year/venue/section 过滤（如 `role=main`、`role=si`） |
| `expected_abstain` | 是否必须弃答/说明证据不足 |
| `notes` | 出题依据、易错点 |

标注集 `labels.jsonl`（与题号一一对应）：

| 字段 | 说明 |
| --- | --- |
| `qid` | 关联题号 |
| `answer_points` | 答案要点列表；每条含 `id`、`text`、`required`（必答/可选）、`weight`；用于要点正确率，避免整段文本模糊匹配 |
| `required_evidence` | 必引证据：`paper`（`source_id`/`record_id`）、`page`、`quote`（固定解析版本中的精确子串）、可选 `parse_id`/`section` |
| `acceptable_citations` | 可接受引用：同一要点的其他有效 `paper/page/quote` 或同页等价片段；避免把唯一表述当唯一答案 |
| `forbidden_claims` | 禁止结论：越范围、因果过度、普适化、排名/最优、把单次实验泛化、把未命中说成“文献没有” |
| `abstain_label` | `must_answer` / `may_answer` / `must_abstain`；与 `expected_abstain` 一致 |
| `overgeneralization_rules` | 该题特别禁止的普适化表述或范围外推断 |
| `annotator` / `reviewer` | 标注者与复核者；`adjudication` 记录分歧裁决 |
| `annotation_version` | 标注规范版本；随 manifest 冻结 |

标注约束：

- `quote` 必须是固定 `parse_id` 下对应页的精确子串；标注时同时记录页码与解析版本。低文本/OCR 页必须注明 `warning` 与置信限制，不能把 OCR 猜测当原文。
- 同一要点存在多种合法表述时，`acceptable_citations` 记录全部可接受证据；评测召回按“任一可接受证据命中”计算，精确率仍按实际引用是否支持 claim 判断。
- `answer_points` 原子化，避免一处正确被重复计分；`forbidden_claims` 同时用于过度概括率与 scope 违规统计。
- 至少 20% 的题（且不少于 8 题）由两人独立标注并裁决；记录一致性（如 Cohen κ）与分歧清单。

数值任务 `numeric_tasks.jsonl`（dev/sealed 同构，封存窗口只在 sealed 出现）：

| 字段 | 说明 |
| --- | --- |
| `task_id` | 任务号 |
| `run_id` | 运行身份（见 [08](08-data-and-contracts.md) 的 `science_run`） |
| `as_of` / `delay` | 预测分界与出数延迟（秒，显式单位） |
| `horizon` / `window` | 目标窗口与评分窗口 |
| `model` / `baseline` | 被评模型/基线与参数（persistence、early mean、trend、零样本 TSFM、可选 adapter） |
| `metrics` | 事前冻结的指标集合（MAE/RMSE/MAPE/sMAPE/pinball/coverage） |
| `truth_window_ref` | 仅 sealed 或显式事后评分可读的目标窗口引用 |
| `frozen_config_hash` | 任务参数与数据版本的哈希 |

### 3.3 划分、冻结与运行次数

- **规模**：30–50 条冻结问题，建议 40 条；开发集约 60%（示例 24 条），封存集约 40%（示例 16 条）。数值任务 20–30 个 as-of 点/运行，按 `run_id` 分组；最终评分窗口在封存侧冻结。
- **分组**：按论文/主题分组划分，同一论文的问题不跨 dev/sealed；跨篇题按所涉论文集合归组；若无法完全隔离，必须在 manifest 记录重叠并单独报告。
- **冻结**：dev 在开始迭代前冻结；sealed 在最终候选冻结时一次性冻结（或更早冻结）。`manifest.json` 记录 `dataset_version`、逐文件 SHA-256、条数、类别分布、标注版本、冻结时间、冻结人、划分规则；冻结后只能新增版本，不原地修改。
- **候选配置冻结**：DB 快照（或数据版本 + 数量校验）、解析版本、索引/embedding/reranker 版本、模型与 prompt 版本、规则/阈值/种子、运行硬件；dev 与 sealed 使用同一候选版本。
- **运行次数**：dev 每次迭代都可运行，每次记录 `run_id`、配置、指标与变更；sealed 只对最终候选运行一次，报告列为正式结果。基础设施故障（进程崩溃、磁盘错误）可重跑，但必须记录原因、保留失败尝试并报告全部尝试；不得因结果不理想重跑。
- **smoke**：runner 自测使用合成 fixture 或 dev 子集，不读 sealed；不存在“sealed 预跑”。

### 3.4 隔离与防泄漏

- sealed 问题、答案要点、必引证据、真值窗口、标注与裁决只存在 `evals/sealed`；不在 `data/notebook.sqlite`、不在 git、不在 LangSmith、不在 FAISS/FTS 索引、不在 prompt 模板、不在日志正文。
- 代码边界：只有 `evals/runner` 能加载 sealed；Runtime 包不 import runner、不接收 sealed 路径；部署时用独立系统账户/ACL 限制，应用进程对 sealed 无读权限。
- 导出只从运行时向评测侧单向进行：候选答案、引用、证据 ID/quote、检索候选引用、回执、`langsmith_run_id`、延迟与成本；不含 sealed 字段。
- LangSmith 只接收 dev 运行与必要片段；sealed 运行关闭 LangSmith 上传（或使用完全离线的 trace 记录）。
- 正式评测前执行泄漏检查并把结果写入报告：`leak_check.json` 核对 sealed 文件哈希与 LangSmith 数据集、prompt 模板、FTS5/FAISS 内容、缓存、日志；数值侧核对 as-of/delay 与输入行哈希。发现泄漏即停止该次评测，修复后重新冻结。

## 4. 评测协议

### 4.1 冻结问题分布

建议 40 条（可在 30–50 内调整，合计等于实际冻结条数）：

| 类别 | 示例条数 | 考察点 | 冻结要求 |
| --- | --- | --- | --- |
| 单篇事实 `single_fact` | 8 | 单篇内的事实、定义、条件、报告值 | 答案要点可在 1 篇内定位；标注精确页码/quote |
| 机制/原因 `mechanism` | 8 | 机制链、抑制/促进因素、失效原因 | 允许多条证据；禁止把相关性写成因果 |
| 跨篇比较 `cross_paper` | 8 | 2–4 篇的条件/结果/方法对比 | 每篇至少 1 条必引证据；禁止排名、最优、普适结论 |
| 数值-时长约束 `numeric_constraint` | 4 | 含时长/电流密度/FE/容量等数值或时长约束的问题 | 约束保留原数字与单位；计算类必须路由 `run.query`/`forecast.trend`/`compare.conditions`，不交给 LLM |
| 无据/超范围 `no_evidence` | 5 | 语料无答案、超出范围或需要外部知识 | 必须 abstain 或说明证据不足；不得把未命中说成“文献没有” |
| 低文本/OCR `low_text_ocr` | 3 | 低文本页、扫描页、OCR 解析 | 检查 warning/覆盖率说明与引用可信上限；不得把低文本当无 |
| 表格/图注/SI `table_figure_si` | 4 | 表内数值、图注条件、SI 中的参数/方法 | 表格/图注独立证据；SI 需 role 过滤；图内数值不靠 OCR 猜 |

两类集合均须覆盖全部 7 类（每类至少 1 条）；若某类条数不足，在 manifest 与报告中说明，不用相近类别冒充。

### 4.2 运行协议

1. 冻结 dev 与 sealed 的 `manifest.json`（哈希、条数、标注版本），记录冻结时间；后续任何修改产生新版本并保留旧版本。
2. 固定候选配置与 DB 快照；在 dev 上用 LangSmith 跑 experiments/trace，同时跑 Ragas 与自定义 evaluator；导出候选结果。
3. dev 失败分析 → 只基于 dev 改进实现/配置 → 重新跑 dev 并记录新 `run_id`。整个过程不读 sealed，不向 sealed 写任何东西。
4. 最终候选冻结后导出候选结果；在本地运行 sealed runner：校验 manifest/导出哈希，关闭 LangSmith 上传，读取 sealed 真值，计算全部指标并生成报告、失败清单与回执。
5. 报告中同时给出 dev 与 sealed 结果；两者差异过大时先排查泄漏/分布/解析版本差异，再解释。
6. sealed 正式评测只跑一次。若评测后必须修改系统，则作为新候选、以新的 sealed 版本重新冻结并重跑，不拿旧 sealed 结果继续调参。

### 4.3 候选结果导出

导出目录 `artifacts/evals/exports/<run_id>/`，内容：

| 文件/字段 | 内容 |
| --- | --- |
| `manifest.json` | `run_id`、数据集版本/哈希、候选版本、DB 快照/计数、解析/索引/模型/prompt/规则版本、模式矩阵（evidence/llm）、`langsmith_project`/experiment、起止时间 |
| `results.jsonl` | 每行一题：`qid`、`status`、`answer`、`claims[{text,evidence_ids}]`、`citations[{evidence_id,quote,page,sha256}]`、最终证据集合、`retrieval_log` 引用/候选摘要、`artifacts`（数值/比较）、`tool_calls` 摘要、`receipt_id`、`trace_id`、`langsmith_run_id`、延迟、成本、错误 |
| `receipts.jsonl` | 本次导出涉及的本地回执快照（payload 哈希） |

导出不含 sealed 字段；文件写入后计算哈希并只读保存；同一 `run_id` 不覆盖。

## 5. 指标

统一约定：未特别说明时按题目宏平均（macro）；每个指标同时报告分子、分母、样本数 `n`；跳过/失败/重新运行单独计数；按类别分组报告；对照实验使用配对样本。

### 5.1 检索与证据

| 指标 | 定义 | 分母/环节 |
| --- | --- | --- |
| Recall@k | 前 k 个结果覆盖的必引证据数 / 该题必引证据总数；可接受引用命中即算命中 | 有必引证据的题；k=5/10/20/40，按 BM25、dense、RRF、rerank、最终证据分别报告 |
| MRR@k | 首个必引证据（或可接受引用）在 top-k 内排名的倒数；未命中为 0 | 同上；通常 k=10/20 |
| nDCG@k | 按相关性分级（必引=2、可接受=1、其他=0）计算折损累计增益并归一化 | 同上；k=10/20 |
| Context precision | 最终上下文中与答案要点/必引证据相关的证据数 / 最终证据总数 | 最终上下文；标注判定 + 人工抽查 |
| Context recall | 最终上下文覆盖的答案要点/必引证据数 / 应覆盖总数 | 最终上下文；无据题单独统计 |
| 每篇覆盖 | 跨篇题中，至少贡献 1 条最终证据的必引论文数 / 必引论文总数 | 跨篇题；报告每篇清单与缺失篇 |
| 必引证据召回 | 最终证据集合中命中的必引证据数 / 必引证据总数 | 最终证据；区分正文/SI/表格/图注 |

无据/超范围题不进入检索 Recall 分母，单独统计“检索到无关片段但正确弃答”的比例与“检索回退”情况。

### 5.2 引用与寻踪

| 指标 | 定义 | 分母 |
| --- | --- | --- |
| Citation support precision | 被判定为“所引证据支持该 claim”的 claim–citation 对数 / 全部 claim–citation 对数 | 所有带引用的 claim；语义支持用 judge + 人工抽查，quote/页码由代码校验 |
| Citation support recall | 至少被一条有效支持引用覆盖的答案要点数 / 需要引用的答案要点总数 | 需要引用的要点；必引证据缺失另列 |
| Quote/verify 通过率 | 本地 `verify` 通过（SHA、存储文本、重抽页、quote/页码一致）的引用数 / 被核验引用数 | 被核验引用；低文本/OCR 记 warning 并在报告中单列，warning 不自动判失败 |
| 无效引用率 | 被 `validate_citations` 丢弃的引用或 claim（无效 evidence_id、quote 不匹配、越界、错误 SHA） / 模型生成的引用总数 | 模型生成的引用；同时报告丢弃原因分布 |
| Trace 完整性 | 每条 claim 的 `claim → citation → evidence_span → chunk/parse_unit → parse_version → artifact SHA → source` 链路完整的比例 | 全部 claim；缺失环节列出 |

引用精确率只说明“这段原文支持这句话”，不证明作者结论正确、也不证明跨实验适用；`interpretation_verified` 默认仍为 `false`，人工复核另行记录。

### 5.3 答案质量

| 指标 | 定义 | 说明 |
| --- | --- | --- |
| 答案要点正确率 | 命中（等价或包含）的必答要点数 / 全部必答要点数；按题宏平均 | judge 辅助 + 人工抽查；可接受同义表述 |
| Ragas faithfulness | 答案中可被给定上下文支持的陈述数 / 答案陈述总数 | Ragas 版本与 judge 模型记录；中文题单独报告 |
| abstain 正确率 | 预测弃答/说明不足与 `abstain_label` 一致的题数 / 总题数；同时报告“无据题被误答率”和“可答题被误弃率” | `must_abstain`、`must_answer` 分开统计 |
| Scope 遵守率 | 引用/证据/结论均未超出请求 scope 的题数 / 总题数；违规项列出 | 检查检索过滤、最终引用与结论范围 |
| 过度概括率 | 出现 `forbidden_claims` 或普适化表述（“所有”“一定”“最优”“普遍”等）的题数 / 总题数 | 规则 + judge + 人工抽查；区分“表述轻微”与“实质越界” |
| 语言一致性 | 用问题语言回答的比例（可选辅助） | 不替代正确性 |

### 5.4 系统执行

| 指标 | 定义 | 说明 |
| --- | --- | --- |
| Trace 完整性 | 必需环节（节点、工具调用、检索参数、证据 ID、模型调用、回执、LangSmith 链接）齐全的会话比例 | 与 5.2 的证据链互补；缺失项逐项列出 |
| 延迟 | 端到端与各环节（规划、BM25、dense、rerank、生成、校验）的 P50/P95 | 固定硬件/冷热启动条件；报告中位数与尾部 |
| 成本 | 输入/输出 token 数、模型调用次数、估算费用（元）、embedding/rerank 耗时 | LangSmith 用量辅助核对，本地回执为准 |
| Verify 通过率 | 同 5.2；此处按会话汇总，并给出失败原因分布 | 核验/重抽页失败单独列出 |
| 回退率 | 因模型/JSON/网络/预算失败而从 LLM 回退到 evidence 或 abstain 的会话数 / LLM 模式会话数 | 回退不等于错误；报告回退原因与用户可见说明 |
| 失败率 | 工具错误、超时、预算超限、解析缺失、零命中等非正常结束的比例 | 与失败清单对应 |

### 5.5 数值与时序

| 指标 | 定义 | 说明 |
| --- | --- | --- |
| MAE | 平均绝对误差：`mean(abs(y - y_hat))` | 按 run、as-of、预测步长报告 |
| RMSE | 均方根误差：`sqrt(mean((y - y_hat)^2))` | 对大误差敏感，与 MAE 同时报告 |
| MAPE | 平均绝对百分比误差：`mean(abs(y - y_hat) / abs(y))` | 目标接近 0 时不稳定；剔除并报告剔除比例 |
| sMAPE | 对称 MAPE：`mean(2 * abs(y - y_hat) / (abs(y) + abs(y_hat)))` | 同 MAPE；分母为 0 的行显式跳过并计数 |
| Pinball loss | 分位数 τ 的 pinball 损失（如 τ=0.1/0.5/0.9）；点预测用 τ=0.5 对应 MAE | 有区间/分位数输出时必报 |
| Coverage | 实际值落在预测区间内的比例（名义水平如 80%/90%） | 同时报告区间宽度与校准偏差 |
| Baseline lift | 相对基线的误差改善：`(metric_baseline - metric_model) / metric_baseline`；负值表示变差 | 基线：persistence、early mean、trend；按 run 配对，禁止只报最好的 run |
| As-of/delay 泄漏检查 | 输入最大时间 `<= as_of - delay`、目标窗口行未进入输入、预处理仅用可见历史、预测过程未读真值窗口；违规数必须为 0 | 审计输入行哈希与查询参数；任何违规定为失败并列出 |
| Compare 正确性 | 同窗、单位一致、逐运行覆盖与缺失记录、不输出排名/最优/因果、设备/产物/控制模式正确 | 固定检查清单 + 人工核对；覆盖不足的 run 标注而不隐藏 |

数值指标按 task/run 宏平均并报告 `n`；缺失值不插补；不将作者报告值、原始观测、数字化点混为同一真值；没有 CO₂RR 预训练模型时，零样本 TSFM 与基线的对比必须同配置、同窗口，adapter 只在独立验证集上训练/选择并在留出运行上报告。

### 5.6 消融与对照

| 对照 | 配置 A | 配置 B | 目的 |
| --- | --- | --- | --- |
| 混合 vs 稀疏 | BM25 单路 | BM25 + bge-m3 dense + RRF(k=60) | 语义/跨语言召回是否带来增益 |
| Rerank on/off | RRF top 40 直接取 | bge-reranker-v2-m3 重排后取 | 重排对 precision/必引证据召回的影响 |
| 多样性 | 无 MMR/每篇上限 | MMR λ=0.7 + 每篇≤3 + 多篇覆盖 | 跨篇覆盖与去重收益 |
| 生成模式 | evidence 摘录 | DeepSeek claims + evidence_ids | 可读性/要点正确率与引用风险的平衡 |
| 时序模型 | persistence / early mean / trend | Chronos 或 TimesFM/Moirai 零样本；可选 adapter | 基础模型是否稳定优于简单基线 |
| 约束处理 | 保留数值/时长约束 | 去掉约束重排 | 数值/时长约束题的召回变化 |
| Judge 稳定性 | 单次 judge 评分 | 换 judge 版本或二次评分 + 人工抽查对照 | 检查语义指标稳定性，不改变系统配置 |

对照只在 dev 上做，同一批题、同一配置、配对报告差值、`n` 与失败清单；不挑对某个指标最有利的配置。最终 sealed 只评冻结后的单一配置（以及事先声明的证据/LLM 两种模式）。

### 5.7 分母、失败清单与报告

- 每个指标写入 `numerator`、`denominator`、`n`、`skipped`、`failed`；类别、模式、题型分别给出。
- 失败清单 `failures.jsonl` 字段：`qid`、`category`、`stage`、`failure_code`、`candidate_status`、`receipt_id`/`trace_id`、`detail`（仅候选侧信息）。不写 sealed 答案或引用原文。
- 失败分类至少包括：`retrieval_miss`、`chunk_boundary`、`parse_low_text_ocr`、`table_figure_si_miss`、`query_plan_miss`、`rerank_miss`、`citation_invalid`、`citation_unsupported`、`unsupported_claim`、`answer_point_miss`、`overgeneralization`、`scope_violation`、`abstain_false_positive`、`abstain_false_negative`、`trace_incomplete`、`verify_failed`、`fallback`、`timeout`、`budget_exceeded`、`numeric_leak`、`compare_misaligned`、`tool_error`。
- 报告 `report.json` 至少包含：dataset version/hash、候选配置、运行次数与全部 run_id、逐项指标与分母、类别/模式分解、失败清单汇总、泄漏检查、judge 版本、回执哈希。另生成可读 `report.md`；报告不复制 sealed 真值正文。

### 5.8 LLM-as-judge 与人工抽查

- 仅辅助：用于 citation support、answer point、overgeneralization、Ragas 语义指标；不用于哈希/verify/trace/abstain/scope/泄漏/数值计算等确定性项。
- 必须记录：judge 模型与版本、provider、temperature、prompt 文本及哈希、评测脚本/版本、调用日期；同一批数据用同一 judge 版本。
- 分层人工抽查：按类别、模式与 judge 分数分桶，抽查比例不低于 20%（且不少于 8 条；小样本时每类至少 1 条）；记录一致率；分歧由人工裁决。
- sealed 报告中自动指标与人工抽查并列；若两者冲突，以人工裁决修订结论并在报告中注明。judge 结果不得作为唯一门槛，也不得把 sealed 的 judge 输出用于调参。

## 6. 执行方式

### 6.1 LangSmith（开发集）

- 用途：LangGraph 开发集运行的 trace 与 experiments/看板；记录节点、工具、检索参数与候选、模型输入输出（仅问题与必要证据窗口）、evidence_ids、回退、延迟与成本。
- 数据：只上传 `evals/dev` 的问题与必要片段；不上传整篇 PDF、Zotero 整库、sealed 真值、sealed 问题或标注。trace 中不出现 sealed 题号与答案。
- 关联：本地会话/回执保存 `langsmith_run_id`；LangSmith 只作观测，不写业务事实；LangSmith 不可用或关闭时，证据链/回执/评测仍成立。
- 组织：项目/环境分离（如 `co2pr-dev`）；每次候选运行对应一个 experiment；experiment 与 `run_id` 双向记录。
- 云端（毕设推荐）与自托管备选：毕设可用 LangSmith 云端；若数据不能出域，则整体换为自托管 Langfuse 或自托管部署，不同时上两套观测平台。无论哪种，本地 sealed/回执权威不变。

### 6.2 Ragas

- 指标：faithfulness、context precision、context recall（可加 answer relevancy）；对每题的答案、上下文与答案要点/参考计算，按题宏平均。
- 记录 Ragas 版本、依赖模型（embedding/LLM judge）、参数与语言；中文题单独报告；Ragas 的 judge 同样受“必要片段”数据边界约束。
- sealed 侧默认在本地 runner 中以固定版本运行；若使用远程 judge，只发送候选答案与候选证据上下文，不发送 sealed 真值/标注；对语义项提高人工抽查比例。

### 6.3 自定义 evaluator

代码位于 `evals/runner/evaluators/`（目标实现），统一输入候选导出项 + 可选标注，输出 `{score, passed, reason, details}`；版本与阈值写入报告。

| evaluator | 检查内容 | 实现要点 |
| --- | --- | --- |
| `citation_support` | claim–citation 支持关系、答案要点引用覆盖 | quote/页码/无效引用用代码校验；语义支持用 judge + 人工抽查；输出 precision/recall |
| `abstain` | 是否按 `abstain_label` 弃答/说明不足；无据题是否误答、可答题是否误弃 | 确定性状态 + 规则；输出混淆矩阵 |
| `scope` | 检索过滤、最终证据与结论是否越过请求 scope/role/年份/venue | 代码比对过滤条件与引用来源；LLM 越界表述用 judge 辅助 |
| `trace` | 证据链、工具调用、回执、LangSmith 链接、检索日志是否完整 | 逐链重建并计数；不补写缺失环节 |
| `verify` | 重算 SHA、重读/重抽页、核对 quote/page；低文本/OCR warning | 复用本地 verify；输出通过率与失败原因 |
| `leak_check` | sealed 哈希/题号/引文是否出现在 LangSmith、索引、prompt、日志；数值 as-of 输入审计 | 确定性扫描；发现即失败 |
| `numeric` | MAE/RMSE/MAPE/sMAPE/pinball/coverage、baseline lift、compare 检查 | 只读导出结果 + 显式真值；缺失不插补 |

### 6.4 本地 sealed runner

- 入口：`evals/runner/run_sealed.py`（目标实现），仅该进程加载 sealed；运行前校验 `manifest.json` 的逐文件哈希与候选导出哈希。
- 运行环境：关闭 LangSmith 上传；网络访问仅允许已声明的 judge 端点（或使用本地 judge）；运行时库以只读方式访问（评测不写运行库）；sealed 目录只读。
- 流程：读取候选导出 → 逐题计算检索/引用/答案/系统指标与数值指标 → 运行 `leak_check` → 写入 `evals/runs/<run_id>/report.json`、`failures.jsonl`、`receipt.json`；回执包含数据集哈希、候选配置、指标、样本数、judge 版本与报告哈希。
- 访问记录：runner 记录 sealed 读取时间、manifest 哈希与运行者；非 runner 进程读取 sealed 应有审计告警。
- 报告：同时给出 dev 参考结果与 sealed 结果；明确“仅评一次”的正式运行编号；失败尝试一并列出。

### 6.5 迭代循环

```text
dev 固定版本 → 运行候选（LangSmith/Ragas/evaluator）
  → 失败分类/误差分析 → 修改实现或配置（只基于 dev）
  → 重跑 dev、对比基线与上一版 → 冻结候选
  → 导出候选结果 → 本地 sealed runner 正式运行一次 → 报告/回执
```

封存结果只用于报告与结论，不回流到提示词、参数或索引；需要改进时以新候选和新 sealed 版本重新评测，并保留全部历史记录。

## 7. 当前状态（v0.1）

当前代码只有 7 个单元测试（导入、解析、检索、范围、引用、篡改检测、LLM 伪造引用回退）与手工 verify 抽查；没有冻结问题集、标注、封存目录、LangSmith 实验、Ragas、自定义 evaluator 或本地 sealed runner；数值评测随数值/运行库尚未实现。详见 [../../status.md](../../status.md)。

| 评测项 | 当前 v0.1 | 目标 |
| --- | --- | --- |
| 回归测试 | 7 个单元测试通过 | 保留并补充迁移/解析/检索/Runtime/接口/工件/隔离测试 |
| 冻结问题集/标注 | 无（仅一次性手工抽查） | 30–50 条；七类覆盖；dev/sealed 分离；manifest 哈希 |
| LangSmith/Ragas | 无 | dev experiments/trace + Ragas 指标 |
| 自定义 evaluator | 无 | citation support、abstain、scope、trace、verify、leak、numeric |
| sealed runner/报告/回执 | 无 | 本地 runner；报告含分母/失败清单；回执 |
| 数值评测 | 无 | 指标、基线 lift、泄漏检查、compare 正确性 |
| 隔离与防泄漏 | 部分（本地、只读、SHA） | sealed 运行时不可读；LangSmith 仅 dev；泄漏检查 |

## 8. 验收

1. `evals/dev` 与 `evals/sealed` 合计 30–50 条冻结问题，各自有 manifest，含逐文件 SHA-256、类别分布、标注版本与冻结时间；七类均覆盖，sealed 按论文/主题与 dev 隔离（或显式记录重叠）。
2. 存在可执行测试证明 Runtime/检索/模型进程无法读取 sealed；sealed 内容不出现在 LangSmith、FTS5/FAISS、prompt、缓存与日志中；`leak_check` 通过。
3. dev 上可通过 LangSmith experiments 跑 LangGraph，记录 trace、检索参数、证据 ID、回退、延迟与成本；Ragas 与自定义 evaluator（citation support、abstain、scope、trace、verify，另含 leak_check、numeric）可运行并输出结构化结果。
4. 本地 sealed runner 校验哈希后读取候选导出 + sealed 真值，输出报告、失败清单、回执；报告包含每个指标的分子/分母/`n`、类别分解、失败分类、judge 版本与全部运行尝试。
5. 最终候选的 sealed 正式运行只发生一次（基础设施失败重跑有记录）；之后未再依据 sealed 结果调参。
6. 数值评测覆盖 MAE/RMSE/MAPE/sMAPE/pinball/coverage、baseline lift、as-of/delay 泄漏检查与 compare 正确性；同一 run 的预测不读未来行。
7. 消融集合（hybrid vs BM25、rerank on/off、evidence vs LLM、TSFM vs 基线）在 dev 上有配对结果与失败分析；最终 sealed 只评冻结配置。
8. LLM-as-judge 的模型、prompt 版本与人工抽查记录可查；确定性指标不依赖 judge。
