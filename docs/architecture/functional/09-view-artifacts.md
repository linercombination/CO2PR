# M09 · 工件修订与展示

[架构索引](../README.md) · [接口](../../api-contract.md) · [验收](../../acceptance.md)

![工件修订与展示](../diagrams/artifacts.png)

## 权威结果与展示

chart、table、form、timeline、evidence、digitized_table、digitized_curve 均须通过合成渲染。真实资料逐类型启用，未确认数字化仅在带水印的预览区，人工校准保留原图、轴、误差与决定，禁止直接写入 science_observation。表单提交走人工复核。图表、表格、时间线和文字引用同一冻结结果。

按 [M08](08-data-and-contracts.md) 分别计算 input_hash、task_hash、data_hash、spec_hash，覆盖可见输入、完整参数与版本、结果和展示规格。幂等键包含四项及主体、动作与基础版本。预测的 calculation_receipt 即 forecast_receipt，绑定输入、任务和结果，artifact_receipt 再绑定计算回执、工件版本与规格。导出清单列两者，清单摘要外置。

## 渲染协议

长表每行 time_s、signal、kind、value、unit，kind 为 observed 或 forecast。示例的 value 是固定三位小数的展示字符串，哈希保留原串，计算由工具读取规范十进制值。缺测用 null 并附原因，不适用列省略。控件统一为 key、type、options、effect，effect 取 local 或 recompute。Flint 模板锁定字段、单位、轴、模型、区间与分界。模型仅建议配色或非事实文案，标注必须引用既有数据。规格不合法退回可读表格。

浏览可默认最新，核验、复核、导出、比较与评分须锁定 artifact_id、revision 和 data_hash。缩放与显示筛选只改本地。改变截点等计算参数重新授权并追加版本，旧版本可查。导出 PNG、SVG、CSV 或 JSON 均附 provenance。合成样例见[接口](../../api-contract.md)。

## 展示校验

图表必须绑定长表已有列，分数转百分数须由确定性适配器同时换算显示值和单位。禁止替换 kind、自动填空、缺乏依据的排名或跨越预测分界连接实测点。展示单位与图例语义进入 spec_hash，权威数据不变；新规格生成新修订。任务参数不同即使结果相同也保留独立计算出处。数字化导出附原件定位、来源类型、轴映射、误差和审核状态；无校准原图时仅验格式，不作为实测通过。
