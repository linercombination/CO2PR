# 功能架构 05：数值分析：趋势预测与条件比较

日期：2026-12-31  
定位：**最终目标方案**——面向 CO₂RR 稳定性运行时序的确定性运行库、基线/零样本预测、条件比较与显式事后评分；数值不由 LLM 计算，预测不读未来与真值。当前 v0.1 尚未实现本节任何数值能力，见 [../../status.md](../../status.md)。  
关联：[04 共用工具](04-shared-tools.md)、[03 Runtime 与会话](03-runtime-session.md)、[06 寻踪、回执与核验](06-provenance-receipts.md)、[07 独立评测](07-evaluation.md)、[08 数据与契约](08-data-and-contracts.md)、[09 View Artifact](09-view-artifacts.md)；整体位置见 [../overall.md](../overall.md)。

## 1. 目标与边界

**目标**：在材料、器件、工况与数据来源可追溯的前提下，用**早期运行信号**预测未来性能保持/衰减趋势，比较不同运行与条件；为毕业论文提供可复现的基线、对照、评分与可回查工件。

- 研究对象：CO₂RR 稳定性运行时序，例如 FE、电流/电流密度、电位、产物分布随时间或电荷的变化；预测口径默认是“目标时刻的实测样本均值”，不偷换为时间加权平均、失效概率或剩余寿命。
- **无 CO₂RR 预训练时序模型**：不声称拥有或使用 CO₂RR 领域预训练模型；主用模型为零样本基础模型，领域语料只用于选型/评价参考。
- **不交给 LLM**：DeepSeek 只做 query planning（解析 run、as-of、delay、horizon、模型等约束并改写）与受约束的文字说明；不计算数值、不选预测行、不读真值、不决定评分。图表的数据由工具产出，LLM 最多写 `chart_spec`/注释（[09](09-view-artifacts.md)）。
- **边界**：不从论文图读数冒充原始观测（数字化结果另存 `digitized_*` artifact 并人工确认，不作为 `science_observation`）；不把作者报告值与原始运行表混用；不把计划结束、数据中断或缺失当作失效；不用运行时长硬造失效标签；不做因果、最优条件或普适预警结论。
- **本机来源**：Weseler/PiperION 作者 TXT 可只读导入，如 `E:\CO2PR\data\raw\weseler-18391326\FE_PiperION.txt`、`Pot_PiperION.txt`、`ProcParam_PiperION.txt`；旧仓库只读归档，不作为本仓库新验收结果。
- **语料参考**：时序基础模型与对比见 F0631/F0590/F0598/F0662 等；领域 EIS/DRT 参考 F0184/F0110/F0030（无公开代码，只作特征与评价设计参考）；F0588 电池退化、F0664 航空 RUL 有代码，但数据与任务不同，**不可直接迁移为 CO₂RR 结论**。

![数值分析功能架构](../diagrams/numeric.png)

```mermaid
flowchart TD
  SRC["作者原表 TXT/TSV/XLSX<br/>只读原件 · SHA-256"] --> ING["run.ingest<br/>原值 · 物理行 · 单位 · 缺失 · 事件/删失"]
  ING --> R[("science_run · science_source · science_observation")]
  R --> Q["run.query<br/>as_of · delay → 仅可见历史"]
  Q --> B["基线<br/>persistence · early mean · linear trend"]
  Q --> M["零样本主模型 Chronos<br/>对照 TimesFM / Moirai"]
  Q --> C["compare.conditions<br/>同窗 · 覆盖 · 不排名"]
  B --> F["forecast.trend"]
  M --> F
  F --> A["artifact.create → View Artifact<br/>data + spec + provenance"]
  C --> A
  A --> P["persist<br/>output_artifacts · receipts · tool_calls"]
  P --> O["答案 + 工件 + provenance"]
  F -.->|显式事后| SC["forecast.score<br/>真值窗 · MAE/RMSE/pinball/coverage"]
  A -.->|显式事后| SC
  SC --> P
  R -.->|运行时不可达| SEAL["evals/sealed + 本地 runner<br/>最终测试"]
  A -.->|导出预测| SEAL
```

## 2. 数据模型

数值事实源是 `science_run`、`science_source`、`science_observation` 与原始作者表（`artifacts` 中的 SHA-256 原件）。预测、比较、评分结果不另设结果表：以 `output_artifacts`（`data` + `provenance`）和 `receipts`（`forecast`/`compare`/`score`）落盘，由 `tool_calls` 关联。

### 2.1 `science_run`（一次运行的身份与单位）

| 字段 | 说明 |
| --- | --- |
| `run_id`（PK） | 显式稳定的运行 ID；不同工况、器件、重复实验分开；不自动改名/合并 |
| `study` / `doi` / `source_id` | 论文/来源关联；缺失保留 UNKNOWN，不猜 DOI |
| `sha256` | 作者原表 artifact 的 SHA-256（只读原件）；同一 SHA 可被多运行引用 |
| `condition_key` / `control` | 工况键与控制模式（如恒电流/恒电位、间歇/连续）；材料/工况等条件在 `condition_key` 与运行元数据中明确 |
| `device` / `product` | 器件、产物（如 CO）；条件比较的显式字段 |
| `group_key` | 论文/实验组分组键，用于划分与聚合，避免同论文泄漏 |
| `time_column` / `value_column` | 显式列名/表头；不猜列 |
| `time_unit` / `input_unit` / `canonical_unit` | 原表时间单位、原值单位、规范值单位；时间规范为秒，数值单位按 run 声明（如 FE 分数、V、mA cm⁻²）；三者必须显式 |
| `time_zero` | 时间零点/起点定义；显式记录 |
| `created_at` | 入库时间；不参与数据哈希 |

约束：同 SHA、同列、同单位、同条件与同 `run_id` 的重复入库幂等；不同条件不得共用身份；原值不改、缺失不补、单位不猜。单位换算公式/系数、缺失/事件映射写入 `run.ingest` 回执与运行元数据；表头/单位歧义时挂起报错，不自动修正。材料等运行元数据由 `condition_key`、`group_key` 与回执 payload 承载，不猜字段。

### 2.2 `science_source`（来源定位，多对多）

`(run_id, uri, locator)` 为主键；字段含 `kind`（`author_txt/author_table/uploaded_table/zotero_attachment/digitized`）、`sha256`、`role`、`added_at`。保存原表工作表/行区间/物理行等定位与来源说明；一个 run 可引用多个来源（如 FE 与电位来自不同表），每个观测保留物理行与来源定位；来源不被覆盖，只追加。数字化来源必须另有 `digitized_*` 工件与人工确认，不得当作原始观测。

### 2.3 `science_observation`（逐观测）

| 字段 | 说明 |
| --- | --- |
| `run_id` / `physical_row`（联合 PK） | 运行与原始表物理行号；不重排行、不丢行 |
| `t_raw` / `t_s` | 原始时间文本与规范时间（秒）；`t_s` 严格递增、非负；`UNIQUE(run_id, t_s)` |
| `raw_value` / `raw_text` | 原值数值与原文文本（保留小数位/单位/`NA`）；不覆盖 |
| `value` / `unit` | 规范单位下的数值与单位；由显式换算得到；缺失时为 NULL |
| `missing` | 缺失标记（空、`NA`、`nan`、`inf` 等）；不填补、不插值当观测、不当 0 |
| `available_at` / `delay_s` | 来源可用时刻与固定出数延迟；可见性由 `run.query` 按 `t_s ≤ as_of − delay` 与 `available_at ≤ as_of` 判断 |
| `flags` | 事件/删失/质量标记：`event`（`none/planned_stop/data_gap/intervention/failure/unknown`）、`censored`（0/1）、`qc`（重复时间/单位冲突/待人工确认等）；只来自原表或人工确认，不推断 |
| `created_at` | 入库时间；不参与输入哈希 |

规则：

- **原值—规范值分离**：`raw_value`/`raw_text` 保留原文；`t_s`/`value`/`unit` 是显式换算后的规范值；换算规则与单位写入 `science_run` 与 `run.ingest` 回执，可逆回算。归一化（如 z-score）只用于模型输入，且只用截止前可见历史拟合，不写回观测。
- **缺失**：保留原值并置 `missing=1`；不插值、不填补、不把缺测计为 0；评分/比较时单独报告缺失与排除数。
- **事件与删失**：计划结束（`planned_stop`）、数据中断（`data_gap`）、干预（`intervention`）、失效（`failure`）、未知（`unknown`）写入 `flags.event`，删失写入 `flags.censored`；只有记录了失效时刻才可标 `failure`，否则按删失处理。**不得**用运行时长硬造失效标签，也不得把缺测/中断直接当失效。
- 重复时间、负时间、单位冲突等进入 `flags.qc` 或直接 `conflict`；不静默改数据。

## 3. as-of / delay 与防泄漏

### 3.1 可见性语义

- 时间单位为秒；`as_of` 为预测决策时刻，`delay` 为出数延迟假设。`run.query` 按 `t_s ≤ as_of − delay` 且 `available_at ≤ as_of` 判断可见性；`available_at`/`delay_s` 记录在观测中，`as_of`/`delay` 是查询与预测参数（不写回观测）。只用“截止前发生且延迟后已可得”的观测；未记录 `available_at` 时按固定延迟 `delay_s` 推导，任何逐行延迟必须显式记录。
- 协变量/事件同样必须“截止时可知”：静态条件元数据使用截止时快照；只在截止前记录的事件可进入特征；不得使用截止后才知道的失效/干预/标签信息。
- 归一化、缩放、插补策略、异常值阈值等预处理**只在可见历史上拟合**；不得用全序列统计（均值/方差/分位数）或未来窗口信息。
- 预测窗口（`t_s > as_of`）与评分窗口严格分离：`forecast.trend` 的输入只来自 `run.query` 的可见行，函数签名不接收未来窗口；目标窗观测只有显式 `forecast.score` 才能读取。最终测试真值只在 `evals/sealed`，运行时与 LangSmith 不可读。

### 3.2 划分与分组

- 按 **run / 论文 / 实验组** 分组划分开发集与测试集，不把同一运行的滑动窗口随机拆到两边；跨论文/跨研究留出优先；同一 run 的多个 as-of 点共享历史，只能整体落在同一划分。
- 开发集用于选基线/模型/参数与阈值；测试集冻结后只评一次，不调参、不选模型、不改 as-of 网格。最终 sealed 测试配置（as-of 点、delay、horizon、模型/版本、种子、指标、排除规则）事前冻结并哈希。
- `as_of` 网格覆盖早期/中期/后期与不同可用历史长度；难例（短历史、缺失多、数据中断）保留，不因结果差而删除。
- 防泄漏测试必做：注入未来行后结果不变；使用截止后元数据/事件被拒绝或产生不一致；全序列拟合归一化被测试捕获；预测入口无法访问目标窗；同一论文分组跨划分被检测；sealed 路径访问被拒绝。

## 4. 工具

| 工具 | 输入 → 输出 | 关键约束 |
| --- | --- | --- |
| `run.ingest` | 原表 artifact `sha256`、`run_id`、study/条件字段、列名、`time_unit`/`input_unit`/`canonical_unit`、`time_zero`、事件/删失映射 → `science_run/source/observation`、行数/缺失数、回执 | 显式单位；原值不改；缺失不补；同 SHA/run 幂等；歧义挂起 |
| `run.read` | `run_id`、物理行区间或时间区间 → 原值/规范值/缺失/事件/删失/来源定位 | 只读；用于审计/人工复核；不用于预测特征 |
| `run.query` | `run_ids`、`as_of`、`delay`、可选窗口 → 仅可见观测、截止时刻、行数、`input_hash`、可用协变量 | `as_of`/`delay` 必填；不返回未来行；写 `tool_calls`/回执 |
| `forecast.trend` | `run_id`、`as_of`、`delay`、`horizon`、模型/参数 → 预测点/区间、目标时刻、`as_of`/`delay`/模型/版本/参数/`input_hash`/`data_hash`/状态 | 只读可见行；不读真值；输出交 `artifact.create`；写 `forecast` 回执 |
| `compare.conditions` | `run_ids`、窗口、`as_of`/`delay`、条件字段 → 逐运行覆盖/采样/缺失/事件/均值/变化、差异与可比性提示 | 同窗同单位；不排名、不因果；写 `compare` 回执与 table artifact |
| `forecast.score` | `prediction_ref`、指标、`truth_window` → 配对实际值、指标、分母/排除数、分 horizon/run | 仅显式事后；只在此读取目标窗；写 `score` 回执；不在普通预测路径 |

工具契约、allowlist、错误码与预算见 [04](04-shared-tools.md)。

## 5. 基线与模型

### 5.1 必须报告的基线

| 基线 | 定义 | 约束 |
| --- | --- | --- |
| `persistence` | 用最后一个可见观测值作为未来各步预测（持平） | 不读未来；预测时刻的目标时间显式 |
| `early_mean` | 用早期窗口均值（如前 `k` 个可见点或前 `d` 时长，窗口定义事前冻结） | 窗口只用可见历史；规则固定、可复现 |
| `linear_trend` | 在可见历史上做线性回归（窗口/是否最后一段事前冻结）外推 | 只拟合可见历史；物理裁剪与原始外推分开记录 |

基线是验收的下限：任何模型/适配器必须与基线在同一 as-of 网格、同一 delay、同一目标、同一评分口径下对比；不得只报模型不报基线。

### 5.2 零样本模型与适配

- **主用 1 个零样本模型：Chronos**；TimesFM、Moirai 作为开发集对照，不双主用。若开发集冻结结论改用 TimesFM/Moirai 为主用，只保留一个主用并在 [decisions](../../decisions.md) 记录，不在 sealed 测试上更换。
- 模型只接收可见历史序列与显式协变量（如有）；不微调、不在测试集训练、不使用 CO₂RR 之外任务的结论冒充本任务结论。版本/权重哈希/设备/上下文长度/分位数水平等全部入回执。
- **适配器最多 1 个**：仅当开发集表明零样本不足时，选 AdaPTS 或 TFMAdapter 之一（只选一个），只在训练分组上拟合，配置冻结后评 sealed；不得同时叠加多个适配器或在测试集调整。
- 无 CO₂RR 预训练模型；不声称领域 SOTA。模型输出若为分位数路径，保留原始分位与区间定义；确定性基线的区间只能用可见历史的残差分位数/明确方法构造并注明，不伪造区间。
- 数据不足（可见点数/跨度低于事前阈值、目标 horizon 超出可支持范围）→ `insufficient_data`，abstain，不硬给预测。

## 6. 预测输出、条件比较与工件

### 6.1 `forecast.trend` 输出

| 字段 | 说明 |
| --- | --- |
| `run_id` / `as_of` / `delay` | 预测身份与可见性边界 |
| `horizon` | 步数与目标时刻列表；目标时间网格事前定义 |
| `model` / `model_version` / `checkpoint_hash` | `persistence`/`early_mean`/`linear_trend`/`chronos` 等与实际版本 |
| `params` | 窗口、分位水平、上下文长度等；规范化后入哈希 |
| `visible_rows` / `input_hash` | 可见行引用与输入哈希（行键、原值/规范值、单位、run、as_of/delay） |
| `predictions` | 每步 `{t, value, lower?, upper?, quantile?}`；保留原始外推值与物理裁剪值（如 FE 的 0–1/0–100% 边界）并分别标明 |
| `interval` | 区间水平与方法（分位数/残差经验分位数）；无区间时显式为空 |
| `status` / `warnings` | `ok` 或 `insufficient_data` 等；降级/裁剪/短历史 warning |
| `receipt_id` / `artifact_id` / `revision` | 回执与 View Artifact 引用（首次生成 `artifact_id`；数据/参数/spec 变化产生新 `revision`，旧 revision 保留） |

预测结果以 `artifact.create` 落为 `output_artifacts`（chart/table；PK 为 `artifact_id, revision`），`data_hash` 覆盖数据与参数，图表另记 `flint_version`，`provenance` 含 `receipt_id` 与 `langsmith_run_id`。答案文字只能引用这些数值，不得另算或改数。

### 6.2 `compare.conditions` 规则

- 只比较**同一时间窗、同一变量与规范单位**的运行；`run_ids` 显式列出，允许不同采样网格，但逐运行报告覆盖、采样间隔、缺失与事件。
- 输出逐运行摘要（均值、首末变化、覆盖等，定义写明）、条件/材料/器件/控制模式与可比性提示；**不排名、不输出最优条件、不归因因果**。
- 跨研究比较必须单独标注可比性限制；不拼接不同实验曲线；同一研究内也要区分运行/工况；缺失与低覆盖不得用插值掩盖。
- 比较同样遵守 as-of/delay 可见性；输出 table artifact + `compare` 回执。

## 7. 显式事后评分

- `forecast.score` 只在用户显式评分请求或评测 runner 中调用，不在预测路径内自动触发；预测/工件先冻结，再读取目标窗观测配对。评分不得回写或修改预测，也不得用评分结果在测试集上调参。
- 配对规则事前冻结：按目标时刻 `t` 精确配对；缺失目标、事件/删失导致的不可观测、越界外推分别计数并从相应指标分母中排除，**报告分母与排除数**；不补值。
- 指标：
  - `MAE`、`RMSE`：主指标；分 horizon、分 run 报告，并区分原始外推值与裁剪值；
  - `MAPE`：慎用；真实值接近 0 或低于事前阈值时不稳定，需事前定义阈值，排除样本并报告排除数/分母；不得只报 MAPE；
  - `sMAPE`：同样慎用，仅作辅助并写明定义与分母；
  - `pinball loss`：有分位数预测时按分位水平报告；
  - `coverage`：有区间时报告名义水平下的经验覆盖率与分母；无区间不得报覆盖率；
  - 可选方向正确率（上升/下降/持平阈值事前定义），只作辅助。
- 聚合：同时报告逐 run、逐 horizon 结果；跨 run 汇总须标明 micro（按目标点数）或 macro（按 run）口径与分母；失败/弃答单列，不混入“预测成功”分母。
- 评分输出：配对行、指标、分母/排除数、配置哈希、`score` 回执与 table artifact；不得挑选最好窗口/运行。显式评分中的目标窗来自项目 `science_observation`；最终 sealed 评测的目标真值只在 `evals/sealed`，由本地 runner 使用，不经运行时工具。

## 8. LangGraph numeric 子图

```mermaid
flowchart LR
  Q["问题/任务<br/>run_id · as_of · delay · horizon · model"] --> PL["plan<br/>规则 + 可选 LLM：仅解析约束/改写"]
  PL --> RQ["run.query<br/>t ≤ as_of − delay"]
  RQ --> B["基线<br/>persistence / early mean / linear trend"]
  RQ --> Z["零样本主模型<br/>Chronos；TimesFM/Moirai 仅开发集对照"]
  RQ --> C["compare.conditions"]
  B --> F["forecast.trend"]
  Z --> F
  F --> AR["artifact.create"]
  C --> AR
  AR --> PS["persist<br/>output_artifacts · receipts · tool_calls"]
  PS --> FN["finalize<br/>答案 + 工件 + provenance"]
  F -.->|显式事后| SC["forecast.score"]
  AR -.->|显式事后| SC
  SC --> PS
```

节点职责：

| 节点 | 职责 | 约束 |
| --- | --- | --- |
| `plan` | 解析 run、as-of、delay、horizon、模型与指标；缺参数时向用户确认或 abstain | 规则优先；LLM 仅做约束抽取/改写，记录 prompt/model；失败回退规则；不计算、不读数据 |
| `run.query` | 按 as-of/delay 取可见行与协变量 | 必填边界；未来/真值不可见 |
| `forecast.trend` / `compare.conditions` | 确定性基线/零样本预测或同窗比较 | 模型版本/参数/种子固定；输出哈希；不足则 abstain |
| `artifact.create` | 把预测/比较结果封装为 View Artifact | 数据来自工具；LLM 只写 spec/注释 |
| `persist` | 写 `output_artifacts`（`artifact_id` + `revision`）、`receipts`、`tool_calls`、`run_id` 引用 | 追加写；旧 revision 不可变；本地为权威 |
| `finalize` | 返回答案、工件、provenance、receipt id | 不引入工具之外的数值 |
| 显式 `forecast.score` | 仅在用户请求评分/评测时读取目标窗并评分 | 不在普通预测路径；独立回执；不回写预测 |

Runtime 的 `route` 依据显式 mode/意图把数值请求路由到 numeric 子图；文献问答中的数值/时长/趋势/比较问题同样转 numeric，不交给 LLM 计算（[03](03-runtime-session.md)、[10](10-rag-pipeline.md)）。预算、超时与失败语义按 [04](04-shared-tools.md)；状态与会话检查点按 [03](03-runtime-session.md)。

## 9. View Artifact 交互

- 预测/比较结果生成 `chart`/`table` artifact：`data` 来自 `forecast.trend`/`compare.conditions`，`provenance` 含工具、`run_ids`、`params`、`as_of`/`delay`、`input_hash`、`data_hash`、模型/版本与 `flint_version`。
- **as-of 滑块 / delay / horizon / 运行选择**等会改变权威数值的交互必须回调后端：`POST /api/artifacts/<artifact_id>/recompute` → 重新执行 `run.query` + `forecast.trend`/`compare.conditions` → 生成新工件与出处；前端不自行重算或截取真值。hover/inspect/图例开关等纯展示交互由 Flint 在前端处理。
- 导出 PNG/SVG/CSV/JSON 带同一份 provenance 与数据哈希；CSV 保留 run/行/单位/缺失/参数；导出写 `export` 回执（[09](09-view-artifacts.md)、[06](06-provenance-receipts.md)）。
- 人工确认/争议（如数字化、事件/删失判定）通过表单写 `human_reviews`，不直接改原始观测；具体见 [06](06-provenance-receipts.md)。

## 10. 观测与评测

- **LangSmith（开发集）**：记录数值子图节点、工具调用、参数、模型版本、延迟与开发集实验（基线 vs 零样本 vs 对照），用于选型与排查；只关联 `langsmith_run_id`，不上传原始表全文、不读/不传 sealed 真值；本地 `receipts`/证据链仍是权威。
- **sealed（最终测试）**：冻结的 as-of 网格、run/论文分组、门限与评分配置；本地 `evals/sealed` + 本地 runner 读取导出的预测/回执与封存真值；测试集只评不调参；报告含分母、排除数、逐 run/horizon 指标与失败清单（[07](07-evaluation.md)）。
- 评测口径与生产 `forecast.score` 一致：同一配对/排除/聚合规则；评分配置哈希与数据版本入回执。

## 11. 验收条件

1. 能以 Weseler/PiperION 作者 TXT 完成 `run.ingest`：原值、物理行、单位换算、缺失、事件/删失保留；重复入库幂等；单位/表头歧义被拒绝并记录。
2. `run.query` 在所有测试中只返回 `t ≤ as_of − delay` 的观测；注入未来行、截止后元数据/事件、全序列归一化均被防泄漏测试捕获；缺 `as_of`/`delay` 被拒绝。
3. persistence、early mean、linear trend 三个基线 + 1 个主用零样本模型（Chronos）在同一 as-of 网格产出预测；输出含 `as_of`/`delay`/`horizon`/模型/版本/参数/`input_hash`/`data_hash`/区间定义；历史不足时正确 abstain。
4. `forecast.score` 仅显式事后可调用；读取目标窗观测；按目标时刻配对；MAE/RMSE 必报，MAPE/sMAPE 按阈值排除并报分母，分位数报告 pinball，有区间才报 coverage；分 horizon/run 与汇总口径清楚。
5. `compare.conditions` 只做同窗同单位比较，报告覆盖/缺失/事件/可比性；不排名、不因果、不拼接不同实验。
6. numeric 子图驱动 `output_artifacts` 生成 Flint 图表；as-of 滑块回调后端重算并生成新 provenance；导出带数据哈希与回执；全过程无 LLM 算数。
7. 开发集在 LangSmith 留痕，最终测试在本地 sealed runner 冻结运行；无真值泄漏、无测试集调参；回执可由 [06](06-provenance-receipts.md) 的 verify 复核（源 SHA、可见行、参数、模型版本、数据哈希、评分配对）。

## 12. 当前状态（v0.1）

| 能力 | 当前 v0.1 |
| --- | --- |
| `science_run` / `science_source` / `science_observation` | 未实现；当前库仅有文献证据相关 11 个常规表 + FTS5（`chunks_fts`） |
| `run.ingest` / `run.read` / `run.query` | 未实现 |
| 基线/零样本模型/适配器 | 未实现；无 CO₂RR 预训练模型 |
| `forecast.trend` / `compare.conditions` / `forecast.score` | 未实现 |
| `output_artifacts` / Flint 图表 / as-of 交互 | 未实现 |
| 本机作者 TXT | 仅作为目标输入存在（`E:\CO2PR\data\raw\weseler-18391326\` 等，只读）；尚未导入 |

当前实现与目标差距以 [../../status.md](../../status.md) 为准；旧仓库中的数值研究基础不作为本仓库已实现能力或验收结果。