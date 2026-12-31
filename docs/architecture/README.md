# 架构阅读入口

[系统边界](overall.md) · [多页可编辑图源](diagrams/co2pr-architecture.drawio) · [接口](../api-contract.md) · [复验矩阵](../review-matrix.md)

![模块总览](diagrams/functions.png)

第 1 页给出系统边界，第 2 页列模块协作。总图自上而下读，蓝色为共享服务，绿色为证据或可用输出，紫色为计算，橙色为授权与复核，红色为限制或隔离对象。总图箭头表示调用与输出传递，第 2 页标明依赖和冻结交接，第 5 页标明状态转换，第 10 页从记录指向被引用对象；其余页按数据或操作流向阅读。虚线分别表示单题投递、关联表引用或有预算的补查。模块依赖以[实现表](../implementation/final-module-implementation.md)为准，不从颜色推断权限。

|规范|图|
|---|---|
|[M01 · 工作台与请求范围](functional/01-interaction-workspace.md)|[第 3 页](diagrams/interaction.png)|
|[M02 · 文献入库与发布](functional/02-literature-evidence.md)|[第 4 页](diagrams/literature-evidence.png)|
|[M03 · 会话与人工中断](functional/03-runtime-session.md)|[第 5 页](diagrams/runtime.png)|
|[M04 · 工具调用与权限](functional/04-shared-tools.md)|[第 6 页](diagrams/tools.png)|
|[M05 · 实验身份与时序回测](functional/05-numeric-analysis.md)|[第 7 页](diagrams/numeric.png)|
|[M06 · 出处核验与审计](functional/06-provenance-receipts.md)|[第 8 页](diagrams/provenance.png)|
|[M07 · 评测权限与数据流](functional/07-evaluation.md)|[第 9 页](diagrams/evaluation.png)|
|[M08 · 数据身份与版本](functional/08-data-and-contracts.md)|[第 10 页](diagrams/data.png)|
|[M09 · 工件修订与展示](functional/09-view-artifacts.md)|[第 11 页](diagrams/artifacts.png)|
|[M10 · 检索与证据充分性](functional/10-rag-pipeline.md)|[第 12 页](diagrams/rag.png)|

使用 Next AI Draw.io 加载同一图源，按页编辑并导出同名 PNG。章节及图中出现的缩写服从 M08 的字段定义。
