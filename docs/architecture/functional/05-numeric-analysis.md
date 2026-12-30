# 功能架构 05：数值分析（趋势预测与条件比较）

日期：2026-12-31  
状态：⬜ **规划**。本仓库**尚未实现**数值运行库、趋势预测/条件比较工具；旧仓库有 Weseler/PiperION 等研究基础，但不在本仓库声称已完成。  
对应流程图：**F（趋势预测）**、**G（条件比较）**，以及 **C 的 science_run/observation**。  
整体关系：见 [../overall.md](../overall.md)；Runtime 见 [03](03-runtime-session.md)；工具见 [04](04-shared-tools.md)；数据见 [08](08-data-and-contracts.md)。

## 1. 目标与边界

- 目标：在材料、器件、工况明确且可追溯的前提下，用**早期运行信号**预测后续性能保持/失稳风险，并比较不同条件/运行；为毕业论文提供可复现的基线、对照与评价。
- 输入：作者原始 TXT/TSV/XLSX 运行表（原值、时间列、值列、单位、缺失、运行身份），以及文献/来源关联。
- 输出：预测值/区间、比较摘要、评分、图表、回执；不输出“最优条件/因果/普适预警”的越界结论。
- **不**从论文图读数冒充原表；**不**把作者报告值与原始观测混用；**不**把计划结束/数据中断/缺失当作失效；**不**用运行时长硬造失效标签。

## 2. 功能架构图

![数值分析功能架构](../diagrams/numeric.png)

```mermaid
flowchart TD
  A["作者原表 TXT/TSV/XLSX<br/>原值 · 物理行 · 表头"] --> B["run.ingest<br/>原值不可改 · 显式单位映射 · 缺失标记"]
  B --> C["science_run / science_source / science_observation<br/>run_id · study · condition · device · product · t · raw_value · value"]
  C --> D["run.query（as-of / delay 可见行）"]
  D --> E["forecast.trend<br/>末值/早期均值/趋势基线…"]
  D --> F["compare.conditions<br/>同窗逐运行汇总 · 覆盖 · 网格差异"]
  E --> G["forecast_result / 回执<br/>as-of · delay · 窗口 · 输入哈希 · 模型版本 · 原始/裁剪值"]
  F --> H["comparison_result / 回执"]
  G --> I["forecast.score（显式事后）<br/>读取 truth_window · 配对实际行"]
  C --> I
  G --> J["chart.render / 结果导出"]
  H --> J
  I --> J
  J --> K["独立评测（只读导出回执 + 封存真值）"]
```

## 3. 数据模型（目标，见 08）

| 表 | 作用 | 关键约束 |
| --- | --- | --- |
| `science_run` | 一次运行的稳定身份与变量映射 | `run_id` PK；study/DOI；condition_key/control/device/product；`sha256`→artifact；time_column/value_column/input_unit；缺一不可 |
| `science_source` | 运行来源（uri+locator，多对多） | 保留原始文件/工作表/行区间，可多来源；不覆盖 |
| `science_observation` | 逐观测（物理行） | `(run_id, physical_row)` PK；`t`、`raw_value`、`value`、缺失；原值不覆盖，缺失不补造 |
| `forecast_result`（规划） | 一次预测的输入/参数/输出 | as_of/delay/窗口/模型/输入行哈希；原预测与裁剪值分开 |
| `comparison_result`（规划） | 同窗比较摘要 | 窗口、每运行覆盖、设备/产物/控制模式；不排名/不因果 |
| `receipts` | 追加回执 | 记录工具、参数、数据哈希、模型版本、状态 |

## 4. 关键处理规则

### 4.1 入库（run.ingest）

- 读取作者原表：保留原始文件 SHA-256、物理行号、原值文本；列名/时间列/值列必须显式指定；不猜表头。
- 单位：必须显式声明（如 FE 的 `fraction`/`percent`，时间 s/min/h）；换算规则记录在回执；不根据数值范围猜单位；表头冲突/歧义 → 挂起而非自动修正。
- 缺失：`nan/inf/空/NA` 等 → 保留原值并标记缺失；不填补、不插值当观测；不把缺测当 0。
- 身份：`run_id` 稳定；`study`/DOI、材料/器件/产物/工况、控制模式必须明确；同 SHA 同运行幂等；不同运行不得共用身份；同一电池不同工况/后做实验分开。
- 时间：严格递增、非负；时间单位/零点/采样周期显式；不自动推断仪器延迟。

### 4.2 趋势预测（forecast.trend）

- 输入：`run_id`、`as-of`（分界时刻）、`delay`（出数延迟假设）、预测窗口/步长、模型/参数。
- **可见性**：只读取 `t <= as_of - delay` 的观测；评分/真值窗口（`t > split`）只能由 `forecast.score` 读取；预测函数不得读未来行。
- 基线优先：末值持续（persistence）、早期均值、线性/趋势；复杂模型（Chronos 等）作为后续对照，不预设优于基线。
- 样本/时间不足 → 输出 `insufficient_data` / abstain，不硬给预测。
- 输出：原预测、物理裁剪值、输入行哈希、as-of/delay/窗口、模型/版本、状态；与真值分开存储；不得用真值调参。
- 预测目标是实测样本均值（明确口径），不等同时间加权平均/失效预警。

### 4.3 条件比较（compare.conditions）

- 只比较**同一时间窗**内各运行；允许不同观测网格，但必须逐运行记录覆盖、采样间隔、缺失。
- 输出逐运行汇总（均值/变化/覆盖/条件/设备/产物/控制模式）；不输出排名、因果、最优条件或预警。
- 跨研究比较需单独论证可比性；不拼接不同实验曲线；同研究内也要区分运行/工况。

### 4.4 评分（forecast.score，显式事后）

- 只由显式事后入口调用；配对预测与目标时刻实际观测行；分别报告原预测/裁剪值/真实观测。
- 指标：MAE/中位数/P90、分时段/分运行、方向是否正确（如恢复/下降）；评估以事前冻结的配置与独立数据为准。
- 不修改越界观测；缺失标签不冒充失败预测；只有评分入口读取真值窗口。

## 5. 防泄漏与可复现

- 时间切分：`as-of/delay/split` 明确；输入只含可见历史；目标/真值独立窗口。
- 分组：同一论文/实验组/同运行的滑动窗口不随机拆到训练/测试；跨论文/跨研究留出优先；预处理（缩放/插补/特征）只在训练集拟合。
- 版本：数据 SHA、解析/单位规则、模型/特征/随机种子、代码版本写入回执；重跑同输入应得到同结果（确定性基线）。
- 评测隔离：独立评测只读导出的预测/评分回执 + 封存真值，不读运行时库；见 [07](07-evaluation.md)。

## 6. 工具与 Runtime 接入（规划）

| 工具 | 输入 | 输出 |
| --- | --- | --- |
| `run.ingest` | 原表文件、run_id/study/条件/设备/产物、列与单位 | 观测数/缺失数、SHA、回执 |
| `run.read` / `run.query` | run_id、物理行 / as-of/delay | 原值/规范值/物理行/来源；只读可见行 |
| `forecast.trend` | run_id、as-of、delay、窗口/模型 | 预测/裁剪值/输入哈希/版本/状态/回执 |
| `compare.conditions` | run_ids、时间窗、条件字段 | 逐运行摘要/覆盖/差异/回执 |
| `forecast.score` | prediction 引用、真值窗口（显式） | 配对行、指标、回执 |
| `chart.render` | 结果引用、图表类型/参数 | SVG/PNG + 数据/代码/参数哈希 |

Runtime 的 Numeric Executor 负责 as-of/delay/范围与工具调用；数值请求不交给 LLM 计算；文献问答只作为“作者报告值”的旁证，不替代原表。

## 7. 当前状态与验收门槛

| 项 | 状态 | 说明 |
| --- | --- | --- |
| 运行/观测表、run.* 工具 | ⬜ | 本仓库未实现；旧仓库 `run_store.py` 为研究基础，不直接复用旧库 |
| 趋势预测基线（persistence/均值/趋势） | ⬜ | 需按上述可见性/回执重实现 |
| 条件比较 | ⬜ | 需同窗/覆盖/不排名 |
| 评分/真值窗口 | ⬜ | 仅显式事后 |
| 图表/回执 | ⬜ | 数据/代码/参数哈希 |
| 评测 | ⬜ | 见 07 |

**建议第一步**：以 Weseler/PiperION 两个已核验作者 TXT 为样本，先实现 `run.ingest` + `run.query(as-of)` + `forecast.trend`（persistence/early mean/trend 基线）+ 回执；在 20–30 个 as-of 点上做固定留出评分；通过后再扩展比较与跨研究验证。

## 8. 与旧仓库的关系

旧仓库的 `packages/tools/.../run_store.py`、`forecasting.py`、`signals.py` 和 PiPERION 研究文档提供了问题定义、数据经验与基线结果；本仓库不直接复用其实现与数据库，按本功能架构重建并纳入统一的 Runtime/工具/回执/评测。引用旧结果时须注明是历史证据，不是本仓库新验收。
