# 功能架构 09：View Artifact（交互式输出工件）

日期：2026-12-31  
状态：⬜ 规划；图表渲染层已选定 **microsoft/flint-chart**（MIT），待 PoC/实现。  
对应：用户“模型输出 JSON → 前端渲染可交互图表/表单”的设想；整体架构 [../overall.md](../overall.md)；开发计划 [../../development-plan.md](../../development-plan.md) M11。

## 1. 定位

View Artifact 是一次回答/任务的可视化输出物，不是文件系统里的原件 `artifacts/`。它把确定性工具的结果（检索证据、run 观测、预测、比较、数字化结果）封装成前端可渲染、可交互、可导出的 JSON 工件，并绑定数据/参数/版本出处。

支持的 `type`：

| 类型 | 内容 | 渲染方式 |
| --- | --- | --- |
| `chart` | 趋势、对比、散点/Nyquist、分布、误差棒等 | **Flint**（React `<FlintChart>`/`mountChart`；编译到 Vega-Lite/ECharts/Plotly 等） |
| `table` | 行/列/单位/缺失/来源 | React 表格组件（列 schema + 单元格来源） |
| `form` | 人工核验/纠错/标注/参数确认 | JSON Schema 表单渲染；提交写 review |
| `timeline` | 运行事件/采样/失效时刻 | 前端时间线组件 |
| `evidence` | claim/citation 卡片、原文片段、页码/锚点 | 现有引用卡片组件 |
| `digitized_table` / `digitized_curve` | 表格/图数字化结果 + 校准/误差/原图区域 | 表格/Flint/自定义叠加；必须人工确认 |

## 2. 契约（目标）

```json
{
  "artifact_id": "art_...",
  "type": "chart",
  "schema_version": "1",
  "title": "PiperION FE_CO 早期预测 vs 实际",
  "data": {"values": [{"time_s": 7200, "value": 0.2747}]},
  "spec": {"chart_spec": {"chartType": "Line Chart", "encodings": {"x": "time_s", "y": "value"}}, "semantic_types": {"time_s": "Quantity", "value": "Quantity"}, "theme_spec": "economist"},
  "provenance": {"tool": "forecast.trend", "run_ids": ["weseler-piperion-fe-co"], "params": {"as_of_s": 7200, "delay_s": 0}, "data_hash": "...", "schema_version": "1"},
  "interactive": {"controls": ["as_of", "delay"], "events": ["inspect-index"]}
}
```

约定：

- `data` 必须由确定性工具产出（run.query/forecast/compare/检索等），**LLM 不得编造或改数值**；LLM 可生成 `chart_spec`/标题/注释/交互建议，但需 schema 校验并记录来源。
- `provenance` 至少含 `tool/run_ids/params/data_hash`；图表还应记录 `flint_version`；写入 `output_artifacts` 表，`artifact_id` 稳定。
- 交互（hover/brush/legend-toggle/inspect）用 Flint 的 semantic events；as-of/delay/筛选等会改变**权威数值**的交互必须回调后端工具重算，前端不自行算。
- 导出 PNG/SVG/CSV/JSON 时带同一份 provenance/哈希；表格/表单导出保留 schema。
- 评测真值/人工标注的 artifact 状态（`human_verified/disputed`）单独记录，不因重新渲染丢失。

## 3. 架构图

```mermaid
flowchart LR
  TOOL["确定性工具<br/>run.query / forecast.trend / compare.conditions / evidence.search"] --> SPEC["生成 View Artifact JSON<br/>data + spec + provenance"]
  LLM["LLM（可选）<br/>只写 chart_spec/注释，不写数值"] -. 只允许 spec .-> SPEC
  SPEC --> DB[("output_artifacts 表<br/>artifact_id · type · payload · hash · provenance")]
  DB --> API["FastAPI /api/artifacts"]
  API --> RENDER["前端 ArtifactRenderer<br/>FlintChart（chart）/表格 / JSON Schema 表单 / 时间线 / 证据卡"]
  RENDER -->|语义事件/滑块/筛选| API2["后端重算工具<br/>as-of/delay/filter"]
  API2 --> SPEC
  RENDER --> EXPORT["导出 PNG/SVG/CSV/JSON<br/>带 provenance"]
  RENDER --> REVIEW["人工确认/纠错 → /api/review"]
```

## 4. 图表渲染：Flint 选型

- 选型：[microsoft/flint-chart](https://github.com/microsoft/flint-chart)（MIT；v1.1，2026-11 仍更新）；52 种图表、5 个渲染后端（Vega-Lite/ECharts/Chart.js/Plotly/Excel）、14 个主题、23 个交互预设；React `<FlintChart>`、`mountChart`、`assemble*`；支持 PNG/SVG/后端原生 spec；MCP server 可选。
- 用法：作为 **npm 直接依赖 + 薄包装**，先不 fork；MIT 允许后续按需二开新图表模板/主题/后端。
- 前端（Open Notebook fork，Next.js/React）新增 `ArtifactRenderer` 组件：`chart` → Flint；`table/form/timeline/evidence` 用各自组件；`digitized_*` 复用 Flint/表格 + 校准表单。
- 后端是 Python；Flint 的 Python port 仍为预览源码、未发布。因此：图表 spec 可由前端/Node 工具校验/编译，或后端只存 JSON spec + 数据，前端用 Flint 渲染；若需要后端预编译，调用 Node helper/MCP（记录版本），不阻塞主流程。
- 首批 PoC 图表：多序列 FE 时序（预测/实际/裁剪）、EIS Nyquist 散点、误差棒/对比图；检查主题、图例、hover、导出；若某类科学图表 Flint 不支持，再对该类型回退到 ECharts/Vega-Lite 原生 spec，而不是整体换框架。

## 5. 表格/表单/数字化

- `table`：列 schema、行、单位、缺失标记、每行来源（run_id/row/evidence_id）；前端可排序/筛选；导出 CSV 带 hash。
- `form`：JSON Schema（review/parameters）；提交写 `human_reviews` 与 `verification`，保留旧值/新值/操作者/时间/理由；表单不直接改原始数据。
- `digitized_table`/`digitized_curve`：source image region、坐标校准、点/误差、提取工具/版本、审核状态；曲线可先用 Flint 渲染数字化点与拟合；不得把数字化点当原始观测。

## 6. 当前状态与验收

| 项 | 状态 |
| --- | --- |
| View Artifact schema / output_artifacts 表 | ⬜ 规划 |
| Flint 集成 PoC | ⬜ 待做（Open Notebook React 前端 + FlintChart） |
| 图表：趋势/对比/Nyquist/误差棒 | ⬜ |
| 表格/表单/人工复核 | ⬜ |
| 导出 PNG/SVG/CSV + provenance | ⬜ |
| 表格/曲线数字化 artifact | ⬜（后置） |

**验收**：一条 `forecast.trend` 结果自动生成 artifact → 前端 Flint 交互图（as-of 滑块回调后端重算）→ 导出带数据哈希/参数/provenance；一次人工核验表单写 review；篡改/缺数据时 artifact 校验失败并提示。
