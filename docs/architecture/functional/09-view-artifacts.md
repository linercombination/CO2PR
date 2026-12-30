# 功能架构 09：View Artifact（交互式输出工件）

日期：2026-12-31  
定位：**最终目标方案**。View Artifact 是确定性工具产出的可渲染、可交互、可导出的输出工件；当前 v0.1 尚未实现（无 `output_artifacts` 表、无 Flint、无 `ArtifactRenderer`、无 `/api/artifacts`），状态见 [../../status.md](../../status.md)。  
关联：[整体架构](../overall.md)、[01 交互与工作台](01-interaction-workspace.md)、[05 数值分析](05-numeric-analysis.md)、[06 寻踪、回执与核验](06-provenance-receipts.md)、[08 数据与契约](08-data-and-contracts.md)、[10 RAG 最终方案](10-rag-pipeline.md)、[最终模块实现表](../../implementation/final-module-implementation.md)、[模块复用/二开总表](../../implementation/module-reuse-matrix.md)。

## 1. 定位与边界

View Artifact（视图工件）是一次回答/任务的可视化输出物：把确定性工具的结果（运行观测、趋势预测、条件比较、检索证据、表格/图数字化结果等）封装为带 `data`、`spec`、`provenance` 的 JSON 工件，由前端 `ArtifactRenderer` 渲染，并支持本地视图交互、后端重算、人工复核与导出。

### 1.1 同名概念区分

| 名称 | 含义 | 位置 | 是否原始事实源 |
| --- | --- | --- | --- |
| `artifacts`（表） | 原件登记（正文 PDF、SI、源表、图） | 项目 SQLite | 是（原件字节 + SHA） |
| `artifacts/`（目录） | 导入报告、日志、导出文件、评测候选导出 | 文件系统 | 否（过程产物） |
| `output_artifacts` / View Artifact | 输出工件的 `data/spec/provenance` 与 revision | 项目 SQLite + 前端渲染 | 否（原始事实源）；是可校验的输出层事实 |
| `receipts` / `evidence_span` / `science_observation` | 回执、证据锚点、原始观测 | 项目 SQLite / 原件 | 是（上游事实） |

View Artifact **不存原文、不存原始观测，也不替代 `evidence_span` 与 `receipts`**；它只引用上游证据/运行/回执，并把工具结果固化在 `output_artifacts` 的 `data` 与 `provenance` 中。渲染结果、前端临时状态、LangSmith 展示均不是事实。`artifacts/` 目录与 View Artifact 同名不同物：前者是文件系统导出/报告，后者是 `output_artifacts` 表（见 [08](08-data-and-contracts.md)）。

### 1.2 原则

1. **数据由确定性工具产出**：`data` 来自 `run.query`/`run.read`/`forecast.trend`/`compare.conditions`/`evidence.*` 等工具；LLM 只可写 `chart_spec`/标题/注释/交互建议，不得写或改数值。
2. **出处可校验**：每个工件绑定 `tool/tool_version/run_ids/params/data_hash/receipt_id`（图表还含 `flint_version`）；`data_hash` 可重算，旧 revision 不可变。
3. **交互分层**：hover/brush/legend/zoom 等本地视图交互不改权威值；as-of/delay/筛选/条件切换等必须回调后端工具重算，并产生新 revision 或新 artifact。
4. **人工复核不自动通过**：表单提交写 `human_reviews`；数字化/复核结论需显式确认，不静默改原始数据或真值。
5. **导出带出处**：PNG/SVG/CSV/JSON 与 provenance sidecar 一起导出，`data_hash` 可校验；不导出 sealed 真值/标注。
6. **不自造事实**：不把 LLM 文字描述、前端计算、OCR 猜测或渲染中间结果写入 `data`；图内数值不靠 OCR 猜。

## 2. 架构图

![View Artifact 与 Flint](../diagrams/artifacts.png)

```mermaid
flowchart TB
  T["确定性工具<br/>run.query · forecast.trend · compare.conditions<br/>evidence.* · artifact.create"]
  LLM["LLM（可选）<br/>仅 chart_spec / 标题 / 注释"]
  T --> B["Artifact Builder（后端）<br/>schema 校验 · data_hash · provenance · revision"]
  LLM -. "只写 spec，不写 data" .-> B
  B --> DB[("output_artifacts<br/>artifact_id + revision + JSON + provenance")]
  B --> RC["receipts / tool_calls"]
  DB --> API["FastAPI /api/artifacts"]
  API --> R["ArtifactRenderer（Open Notebook 前端）<br/>FlintChart · React 表格 · JSON Schema 表单<br/>时间线 · 证据卡 · 数字化叠加"]
  R -->|"hover / brush / legend / zoom（本地视图）"| R
  R -->|"as-of / delay / 筛选 / 条件切换（权威重算）"| API2["后端重算工具<br/>forecast.trend · compare.conditions · run.query"]
  API2 --> B
  R --> EX["导出 PNG / SVG / CSV / JSON<br/>+ provenance sidecar"]
  R --> RV["人工复核/确认表单 → /api/review → human_reviews"]
  DB -. "证据/观测/回执溯源链接" .-> E["evidence_span / science_observation / parse / receipts"]
```

边界：Renderer 只读工件与展示；任何会改变权威数值的操作回到后端工具与 Builder；Builder 是唯一写 `output_artifacts` 的入口。LLM 的虚线只进入 `spec` 字段，永远不进入 `data`。

## 3. 工件类型

| `type` | 内容 | `data` 来源 | 渲染 | 典型交互 | 导出 |
| --- | --- | --- | --- | --- | --- |
| `chart` | 趋势、对比、散点/Nyquist、分布、误差棒、分位数区间 | `run.query`/`forecast.trend`/`compare.conditions`/`evidence.*` | Flint（React `<FlintChart>`/`mountChart`；不支持时按类型回退 ECharts/Vega-Lite 原生 spec） | 本地 hover/brush/legend；as-of/delay/条件切换回后端 | PNG/SVG/JSON/native spec + provenance |
| `table` | 运行观测、比较摘要、证据清单、分类/单位/缺失 | `run.query`/`compare.conditions`/`evidence.*` | React 表格 | 本地排序/高亮；筛选改变权威子集时回后端 | CSV/JSON + provenance |
| `form` | 人工复核、参数确认、标注/纠错、数字化确认 | 当前工件/会话/待确认项（工具预填） | JSON Schema 表单 | 提交写 `human_reviews`；参数变更触发重算 | JSON + 回执 |
| `timeline` | 运行事件、采样、缺失、as-of/delay/目标窗口标记 | `run.query`/`evidence.*` | React 时间线组件 | 本地缩放/选择；窗口/过滤回后端 | JSON/CSV + provenance |
| `evidence` | claim/citation 卡片、原文片段、页码/锚点、warning | `evidence.search`/`evidence.read`/`evidence.excerpt` | 现有引用卡片组件 | 打开 PDF 跳页、trace/verify、人工复核 | JSON + provenance |
| `digitized_table` | 表格数字化结果 + 原图区域/校准/误差/审核 | 数字化工具 + 人工校准 | React 表格 + 原图区域叠加 | 校准/纠错/确认（产生新 revision 或复核记录） | CSV/JSON/PNG 叠加 + provenance |
| `digitized_curve` | 曲线数字化点/误差 + 原图区域/坐标校准/审核 | 数字化工具 + 人工校准 | Flint 散点/折线 + 原图叠加 | 校准/点编辑/确认 | CSV/JSON/PNG 叠加 + provenance |

`type` 扩展需同步 [08](08-data-and-contracts.md) 的枚举、JSON 契约、Renderer 注册表与测试；未注册类型不得静默降级为普通文本。

## 4. JSON 契约

### 4.1 顶层字段

| 字段 | 说明 |
| --- | --- |
| `artifact_id` | 逻辑工件 ID（`art_...`）；同一输出意图下稳定；同 ID 多 revision |
| `revision` | 从 1 单调递增；`(artifact_id, revision)` 唯一；旧 revision 不可变 |
| `type` | `chart` / `table` / `form` / `timeline` / `evidence` / `digitized_table` / `digitized_curve` |
| `schema_version` | 工件 JSON 契约版本（当前 `"1"`；与 `meta.schema_version` 的库版本分开） |
| `title` | 人类可读标题；可由 LLM 起草，但必须与数据/结论一致 |
| `data` | 确定性工具产出的权威数据；结构由 `type` 与 `spec` 约束；不含 LLM 编造值 |
| `spec` | 图表 spec/主题/编码，表格列定义，表单 JSON Schema，时间线配置等；LLM 只可写此字段及标题/注释 |
| `provenance` | 出处对象，见 4.3；`data_hash` 必须与 `data` 重算一致 |
| `interactive` | 本地视图事件与需后端重算的控件声明 |
| `evidence_ids` | 文献类工件的证据锚点列表（可为空）；必须能在 `evidence_span` 解析 |
| `warnings` | 数据不足、未校准、低文本/OCR、数字化未确认、非权威提示等；必须展示 |

可选字段：`session_id`、`created_at`、`spec_source`（`template`/`llm`/`human`）等；扩展字段必须向后兼容并由 schema 校验。

### 4.2 完整示例（chart）

以下示例中的哈希、回执号、run ID 与版本均为占位示意：

```json
{
  "artifact_id": "art_piperion_fe_co_early",
  "revision": 2,
  "type": "chart",
  "schema_version": "1",
  "title": "PiperION FE_CO 早期趋势预测（as-of 7200 s）",
  "session_id": "s_20261231_...",
  "data": {
    "schema": {
      "x": {"name": "time_s", "unit": "s"},
      "y": {"name": "FE_CO", "unit": "fraction"},
      "series": ["actual", "prediction"]
    },
    "rows": [
      {"time_s": 3600, "actual": 0.172, "prediction": null},
      {"time_s": 5400, "actual": 0.181, "prediction": null},
      {"time_s": 7200, "actual": 0.190, "prediction": null},
      {"time_s": 9000, "actual": null, "prediction": 0.195},
      {"time_s": 10800, "actual": null, "prediction": 0.201}
    ]
  },
  "spec": {
    "chart_spec": {
      "chartType": "Line Chart",
      "encodings": {"x": "time_s", "y": "FE_CO", "series": "series"},
      "title": "PiperION FE_CO：早期观测与零样本预测"
    },
    "semantic_types": {"time_s": "Quantity", "FE_CO": "Quantity"},
    "theme_spec": "economist"
  },
  "provenance": {
    "tool": "forecast.trend",
    "tool_version": "1.0.0",
    "run_ids": ["piperion-fe-co-2024"],
    "params": {"as_of_s": 7200, "delay_s": 0, "horizon_s": 10800, "model": "persistence"},
    "data_hash": "sha256:6f0f0e...",
    "flint_version": "1.1.0",
    "receipt_id": "r_...",
    "langsmith_run_id": "ls_..."
  },
  "interactive": {
    "local": ["hover", "legend-toggle", "brush"],
    "recompute": [
      {"control": "as_of_s", "kind": "slider", "tool": "forecast.trend", "requires_backend": true},
      {"control": "delay_s", "kind": "input", "tool": "forecast.trend", "requires_backend": true}
    ]
  },
  "evidence_ids": [],
  "warnings": ["as-of 7200 s 前仅 3 个观测点；区间未校准，不构成失效预警"]
}
```

### 4.3 `provenance` 字段

| 字段 | 说明 |
| --- | --- |
| `tool` / `tool_version` | 产出数据的工具名与版本（如 `forecast.trend@1.0.0`） |
| `run_ids` | 数值/比较为 `science_run.run_id`；文献类用来源/证据标识；不用 LangSmith run id 代替 |
| `params` | 影响数据的全部参数：as-of、delay、窗口、模型、基线、过滤条件、单位、阈值等；规范化 JSON |
| `data_hash` | `sha256`（规范化 `data`）；与顶层数据一致性校验；必须可由 `data` 重算 |
| `flint_version` | 图表编译/渲染所用 Flint 版本；非图表可为 `null` |
| `receipt_id` | 本地回执 ID；可从 `receipts` 反查参数、版本与数据哈希 |
| `langsmith_run_id` | 本次运行的 LangSmith trace 关联；可为 `null`（关闭/无 Key/封存运行）；仅是旁路观测 |

如 `spec`/标题/注释由 LLM 起草，可在 `provenance.llm` 追加 `model`、`prompt_version`、`fields`（仅 `spec`/`title`/`annotations`）；`data` 不得由 LLM 生成或修改。

### 4.4 校验规则

1. **必填与类型**：`artifact_id/revision/type/schema_version/title/data/spec/provenance/interactive/evidence_ids/warnings` 必填；`type` 必须在枚举内；`schema_version` 必须受当前后端支持；`revision` 为正整数。
2. **数据来源**：Builder 只接受确定性工具结果（`data_ref` / 工具返回的 `data`）与受限 `spec`；LLM 输出只可写入 `spec`/`title`/`annotations`，写入 `data` 即拒绝；数值必须有限（禁止 `NaN`/`Infinity`），单位显式，缺失用 `null` 并说明。
3. **哈希**：按规范化 JSON（键排序、UTF-8、无多余空白、数值序列化固定）计算 `data_hash`；必须与 `provenance.data_hash` 一致；校验失败或 `data` 被改动的工件拒绝渲染/导出，并写 `verify` 回执（`kind=verify`）。
4. **ID 与版本**：`(artifact_id, revision)` 唯一；同一逻辑工件新数据/参数/spec 语义变化时 `revision+1`；旧 revision 不可变；同工具 + 同参数 + 同 `data_hash` 的重复构建返回已有 revision（幂等）；另存为新视图生成新 `artifact_id`。
5. **引用**：`evidence_ids` 必须存在于 `evidence_span`，且与 `session_id`/claim 关系一致；`run_ids` 必须存在于 `science_run`（或对应来源）；引用不存在或无权限时拒绝，不渲染“空壳”工件。
6. **Spec 校验**：chart 的 `chart_spec` 通过 Flint schema/编译校验（可由前端/Node helper 或可选 MCP 完成，记录 `flint_version`）；table/form/timeline/evidence 按各自 JSON Schema 校验；`interactive.recompute` 的 `tool` 必须在 allowlist 内。
7. **安全与边界**：工件不得含 sealed 内容/路径；不得包含任意 HTML/脚本；前端转义文本；导出文件名/路径由服务端生成；对未知 `type`/字段给出明确错误，不静默降级。
8. **版本一致性**：`provenance.tool_version`、`flint_version`、解析/模型版本与 `receipts` 记录一致；不一致时报告版本漂移，不重写旧 revision。

## 5. 图表渲染：Flint

### 5.1 选型与能力

- 选型：[microsoft/flint-chart](https://github.com/microsoft/flint-chart)（MIT；52 种图表、5 个渲染后端 Vega-Lite/ECharts/Chart.js/Plotly/Excel、14 个主题、23 个交互预设；React `<FlintChart>`、`mountChart`、`assemble*`；支持 PNG/SVG/后端原生 spec 导出；MCP server 可选）。
- 用法：作为 Open Notebook React 前端的直接依赖 + **薄包装**，先不 fork；保留 MIT 归属与许可证声明；版本固定并写入 `provenance.flint_version`；后续如确有需要再按需二开模板/主题/后端。
- 前后端分工：后端是 Python；Flint 的 Python port 仍为预览源码、**未发布**。因此后端只存 JSON `data` + `chart_spec`（以及 `semantic_types`/`theme_spec`），由前端 `<FlintChart>` 编译渲染；如需预校验/编译，可选 Node helper 或 MCP 服务，记录版本，不阻塞主流程。
- 图表 spec 只描述图表类型、编码、主题、标题/注释与交互配置；不携带、不改写权威数值。渲染时把 `data` 注入；本地交互产生的过滤/缩放只影响视图，不回写 `data_hash`。

### 5.2 首批验证（PoC）

- 多序列 FE 时序：实际值、预测值、裁剪值/区间；验证主题、图例、hover、导出。
- EIS Nyquist 散点（实部/虚部，单位与轴处理）；验证散点/连线/标记。
- 误差棒/对比图（mean±error 或区间）；验证误差棒与分组。
- 若某类科学图表 Flint 不支持或渲染质量不足，**只对该类型**回退到 ECharts/Vega-Lite 原生 spec；同时保留 `flint_version`/渲染器版本与实际后端记录，不整体更换框架。

### 5.3 主题、导出与降级

- 主题：`theme_spec` 记录所用 Flint 主题；下载/嵌入时保持同一主题与数据哈希。
- 导出：Flint 支持 PNG/SVG/原生 spec；图表另可导出底层 CSV/JSON（由 `data` 生成）与 provenance sidecar；导出不重算数据。
- 降级：Flint 不可用/不支持类型 → 使用同一 `data` 与原生 ECharts/Vega-Lite spec 渲染，仍显示 provenance/warnings；不降级为静态图片冒充交互图。
- 可访问性：颜色/图例/轴标签可读；不单靠颜色编码；键盘可操作尽量支持；文本转义。

## 6. 表格、表单、时间线与证据卡

### 6.1 `table`

- `spec.columns`：`key/label/type/unit/nullable/format`；`data.rows`：行值 + 可选行级来源（`run_id`、`physical_row`、`evidence_id`）；缺失用 `null` 并保留 missing 标记；单位在列或单元格显式。
- 来源：`run.query`/`compare.conditions`/`evidence.*`；每行/每列可追溯到观测或证据；不手工补值。
- 交互：本地排序/高亮/列显隐不影响权威值；筛选改变统计子集时回调后端重算并产生新 revision；导出 CSV/JSON 带 provenance。
- 比较表必须保留窗口、覆盖、缺失与条件列；不显示排名/最优/因果（除非有显式工具结果与依据）。

### 6.2 `form`

- 渲染：JSON Schema；字段包括引用复核、claim 复核、工件复核、参数确认、数字化确认/纠错；`data` 由当前工件/工具预填，不凭空新增事实。
- 提交：`POST /api/review` → 写 `human_reviews`（target_type/ref、reviewer、verdict、reason、修订前后值）；不直接改 `science_observation` 原值或原始数据；参数变更走工具重算并产生新 revision。
- 校验：提交前客户端 JSON Schema 校验，服务端再次校验；失败返回字段级错误；保留旧值/新值与理由；冲突不覆盖旧记录。
- 审计：复核记录与工件/引用/回执关联；`claims.verification` 等当前状态按最新 `human_reviews` 派生，历史保留。

### 6.3 `timeline`

- 事件来源：`run.query` 的采样/观测、as-of/delay 与目标窗口、缺失/中断、证据锚点；失效/事件时刻必须由工具给出，不由前端推断。
- 展示：时间轴、缺失区段、可见/不可见分界、窗口；本地缩放/选择；过滤条件改变时回后端重算；不把“计划结束/数据中断”画成失效。
- 导出 JSON/CSV + provenance；时间单位与零点显式。

### 6.4 `evidence`

- 内容：claim 文本、citation 卡片（标题/作者/年份/页码/DOI/quote/证据 ID）、`warnings`；数据来自 `evidence.read/excerpt` 与 `sessions/claims/citations`。
- 交互：打开原文页（`/pdf/<sha>#page=N`）、查看 trace/verify、人工复核；quote 精确原文，不用 LLM 改写替代；低文本/OCR 显示限制。
- 不把证据卡当作“作者结论已被验证”；`interpretation_verified` 默认 `false`；人工复核另记。

## 7. 数字化工件（`digitized_*`）

`digitized_table` / `digitized_curve` 是**单独的工件类型**，表示从表格图片/曲线图中人工辅助提取的结果；与原表/原始观测严格区分：

- **保留来源**：原图 artifact SHA、页码/区域 `bbox`、原图裁剪/叠加；标注哪张图、哪一区域、由谁数字化。
- **坐标校准**：轴名称、单位、刻度点/校准参数、线性/对数；曲线数字化的校准误差；表格数字化的行列/表头映射。`data` 存数字化点/表与误差；`spec` 存校准与叠加配置。
- **不当作原始观测**：`digitized_*` 结果不得自动进入 `science_observation` 冒充作者原值；如用于数值分析，必须作为 `science_source.kind=digitized` 的单独来源，并保留“数字化、未确认/已确认”标记、误差与审核记录；报告中与原始观测分开比较。
- **人工确认**：数字化点/表需人工核对（`form` + `human_reviews`，`verdict=human_verified/rejected`）；确认前工件显示 `warnings` 与“未确认”，不得作为权威结论；确认后仍不改变来源类型。
- **图内数值不靠 OCR 猜**：不能用 OCR 读取图内数值并当作原始数据；OCR 只用于文字/图注并可回查原文；曲线/柱状值必须经数字化与人工确认。
- **导出**：CSV/JSON（点/表 + 误差 + 校准 + provenance + 审核状态）、PNG 叠加；保留原图 region 引用。

## 8. 交互、重算与版本

### 8.1 交互分类

| 交互类别 | 例子 | 是否改变权威值 | 是否新 revision | 执行位置 |
| --- | --- | --- | --- | --- |
| 本地视图交互 | hover/tooltip、brush 选择、legend 开关、zoom、选中、本地排序 | 否 | 否 | 前端/Flint 本地状态 |
| 权威重算 | as-of、delay、预测窗口、role/year/venue/section/OCR 筛选、条件/基线/模型切换、比较窗口 | 是 | 是（新 revision；另存视图则新 artifact） | 后端工具 → Builder → `output_artifacts` |
| 人工复核 | 表单提交、确认/纠错、数字化校准 | 不改原始数据；写 `human_reviews` | 校准改变 `data` 时新 revision；仅复核则附加状态 | `/api/review` 或重算工具 |
| 导出 | PNG/SVG/CSV/JSON + provenance | 否 | 否（新增导出回执） | 前端导出 + 后端回执 |

本地交互仅改变视口/高亮/选择，不写回 `data`，不更新 `data_hash`，不产生新 revision；如需把某个筛选视图保存为结论，必须调用后端重算生成新 revision/artifact。

### 8.2 后端重算流程

1. 控件事件（as-of 滑块、delay 输入、筛选/条件切换）→ 调用 `POST /api/artifacts/<artifact_id>/recompute`（或对应工具接口），携带 `expected_revision` 与参数；前端不自行计算权威数值。
2. 后端校验参数：as-of/delay/窗口合法、在运行时间范围内、筛选值在枚举内、工具在 allowlist；不满足返回明确错误（不返回空图）。
3. 后端执行确定性工具（`forecast.trend`/`compare.conditions`/`run.query` 等），仅读取可见观测；结果 + 参数 → Builder 生成新 `data`、`data_hash`、`provenance`。
4. Builder 写入新 revision（旧 revision 保留），写 `receipts`（含参数、数据哈希、run/as-of/delay）与 `tool_calls`；返回 `{artifact_id, revision, ...}`。
5. 前端以新 revision 重渲染；显示加载/错误/过期（stale）状态；旧视图不被误标为最新；若数据不足/不可用，显示 warning/状态而不是编造点。
6. 同参数 + 同 `data_hash` 的重算幂等返回已有 revision；并发用 `expected_revision` 检测冲突，冲突则重新读取最新 revision 后重试并记录。

典型重算：`as_of_s`/`delay_s` 改变 → `forecast.trend` 只读 `t_s <= as_of - delay` 的观测，重新生成预测与区间；筛选/条件改变 → `compare.conditions`/`run.query` 重新汇总；不将旧预测或旧筛选结果复用到新参数。

### 8.3 版本与并发

- `revision` 单调递增；同一 `artifact_id` 下旧 revision 永久保留、可回放；默认返回最新 revision，`?revision=n` 读取历史。
- 数据/参数/`spec` 语义变化 → 新 revision；仅 `title`/注释/主题等展示元数据变化也可产生新 revision（保留旧值），并记录 `spec_source`。
- 另存为新视图/比较对象 → 新 `artifact_id`（revision 从 1 开始），避免不同语义混在同一历史。
- 导出与复核引用 `(artifact_id, revision)`，避免“最新版”漂移。

## 9. 持久化、修订、回执与审计

### 9.1 写入与存储

- 表：`output_artifacts`（字段与不变式见 [08](08-data-and-contracts.md)）；主键 `(artifact_id, revision)`；`data_json/spec_json/provenance_json/interactive_json/evidence_ids_json/warnings_json` 存规范化 JSON。
- 写入路径：工具结果/参数 → `artifact.create`（后端 Artifact Builder）→ schema + `data_hash` + provenance 校验 → 事务写入 → `receipts`（`kind=artifact`）与 `tool_calls` → 返回前端；LLM 生成的 `chart_spec` 只能在 schema 校验通过后进入 `spec_json`。
- 回执：构建/重算/导出/复核分别写回执；`receipts.payload` 记录工具/版本/参数/`data_hash`/revision/`langsmith_run_id`；导出回执记录文件名、格式、哈希与 sidecar 哈希。
- API：`GET /api/artifacts`、`GET /api/artifacts/<artifact_id>?revision=`、`POST /api/artifacts/<artifact_id>/recompute`、`POST /api/review`；接口形状见 [01](01-interaction-workspace.md)；OpenAPI 描述。
- 不放 sealed：`output_artifacts` 不存 sealed 问题/真值/标注；评测报告与 sealed 运行不生成可被运行时读取的 View Artifact。

### 9.2 导出与 provenance

- 格式：chart → PNG/SVG（Flint）+ 原生 spec + 底层 CSV/JSON；table → CSV/JSON；timeline → JSON/CSV；evidence → JSON；digitized → CSV/JSON + PNG 叠加；form → JSON/回执。
- 每次导出生成 `<name>.provenance.json` sidecar：`artifact_id`、`revision`、`type`、`schema_version`、`tool/tool_version`、`run_ids`、`params`、`data_hash`、`flint_version`/渲染器版本、`receipt_id`、`langsmith_run_id`（若有）、导出时间与导出文件哈希。
- 接收方可重算 `data_hash`、核对 provenance 与回执；不一致的导出不视为有效；导出文件不复写 `output_artifacts` 的权威数据。
- 不导出：sealed 真值/标注、整篇 PDF（仅按证据跳页）、未确认的数字化结果应带 `warnings` 与 `unconfirmed` 标记。

### 9.3 审计与校验

- 重算 `data_hash`；核对 `provenance` 必填字段与 `receipt_id` 存在；核对 `evidence_ids`/`run_ids` 可解析；核对 `flint_version`/工具版本。
- 历史 revision 不可变；发现被篡改/缺字段 → 拒绝渲染/导出并写 `verify` 回执；不自动“修复”为另一份数据。
- 同一工具/参数/版本可重放生成 `data` 并复得 `data_hash`；如因数据版本变化不一致，报告差异并生成新 revision。
- 回执链：`session → tool_calls → receipts → output_artifacts → export`；LangSmith run id 只作旁路关联。

## 10. 与 Open Notebook ArtifactRenderer 集成

- 前端：二开 Open Notebook（Next.js/React）只做 UI；新增自定义 `ArtifactRenderer`，按 `type` 注册组件：`chart → FlintChart`、`table → React 表格`、`form → JSON Schema 表单`、`timeline → 时间线`、`evidence → 引用卡片`、`digitized_* → 叠加/表格`。
- 数据来源：只调我们的 FastAPI（`/api/artifacts`、`/api/review`、`/api/ask` 等）；不读 Open Notebook 自带 RAG/向量库/数据库；不把其 artifact 概念当作事实源。
- 组件职责：纯渲染 + 本地视图交互 + 触发后端重算/复核/导出；不自行计算均值、FE、覆盖率等权威数值；不直接改 `data`；未知类型/校验失败显示明确错误与 provenance 信息。
- 展示要素：标题、图表/表格、warnings、provenance 面板（工具、参数、run_ids、`data_hash`、`flint_version`、receipt、LangSmith link）、revision 切换、导出按钮、复核入口、证据跳转/trace/verify。
- 命名：在 UI/代码中把 View Artifact 称为 `ViewArtifact`/`output_artifact`，与文件 `artifacts/`、原件 `artifacts` 表区分；路由与 API 命名不混用。
- 集成验收：从 `/api/ask` 返回 artifact → Renderer 渲染 → as-of 滑块触发后端重算生成新 revision → 导出带 provenance → 表单复核写 `human_reviews`；全链路不经过 Open Notebook 默认 RAG；同一 artifact 在刷新/重开后按 `(artifact_id, revision)` 可恢复。

## 11. 当前状态（v0.1）

当前 v0.1 **未实现** View Artifact：没有 `output_artifacts` 表，没有 Flint 集成、`ArtifactRenderer`、`/api/artifacts`、交互重算、导出与 provenance sidecar、数字化工件；现有 `artifacts/` 目录只有导入报告/日志/截图等文件，不是 View Artifact。临时单页 Web 只有证据摘录/引用/PDF 跳页/trace/verify，不构成 View Artifact。详见 [../../status.md](../../status.md)。

| 能力 | 当前 v0.1 | 目标 |
| --- | --- | --- |
| `output_artifacts` 表/JSON 契约 | 无 | 7 类工件；`artifact_id + revision`；`data_hash` 可重算 |
| Flint 图表 | 无 | `<FlintChart>` + 薄包装；PoC 多序列 FE/Nyquist/误差棒；不支持时回退 |
| 表格/表单/时间线/证据卡 | 无（仅证据摘录/引用） | React/JSON Schema；复核写 `human_reviews` |
| 交互重算 | 无 | as-of/delay/筛选回调后端；新 revision；回执 |
| 导出 | 无 | PNG/SVG/CSV/JSON + provenance sidecar；`data_hash` 校验 |
| 数字化工件 | 无 | `digitized_table`/`digitized_curve`；校准/原图区域/人工确认；不当作原始观测 |
| Open Notebook ArtifactRenderer | 无（临时单页） | 二开前端注册渲染器与 FastAPI 集成 |

## 12. 验收

1. 一条 `forecast.trend` 结果可生成 `chart` 工件（`output_artifacts` 落库），前端在 Open Notebook 二开界面用 `<FlintChart>` 渲染多序列 FE 图（实际/预测/区间）；主题、图例、hover 可用。
2. as-of/delay/筛选/条件切换回调后端工具重算，产生新 revision/artifact 与回执；旧 revision 保留；前端不自行计算权威数值；无数据时返回明确状态/warning。
3. `data_hash` 可由 `data` 重算且与 `provenance.data_hash` 一致；篡改 `data`/provenance/回执或缺失 `evidence_ids`/`run_ids` 时校验失败并提示；LLM 无法把数值写入 `data`。
4. 导出 PNG/SVG/CSV/JSON 时带 provenance sidecar，`data_hash` 可校验；导出不改变权威数据；不导出 sealed 内容。
5. `table`/`form`/`timeline`/`evidence` 四类工件可渲染；表单提交写 `human_reviews`，不直接改原始数据；复核状态可查询；人工复核不自动通过。
6. `digitized_table`/`digitized_curve` 带原图区域、坐标校准、点/误差、审核人与人工确认；未确认时显示 warning；不冒充原始观测；图内数值不靠 OCR 猜。
7. Flint 不支持的科学图表类型有明确回退（ECharts/Vega-Lite 原生 spec），仍保留 `data`/provenance/warnings；`flint_version` 与渲染器版本记录在案。
8. 与 Open Notebook 二开前端集成：`/api/artifacts`、`/api/review`、`/pdf/<sha>`、trace/verify 联动；刷新/重开后按 `(artifact_id, revision)` 恢复；全链路不依赖 Open Notebook 自带 RAG/数据库。
