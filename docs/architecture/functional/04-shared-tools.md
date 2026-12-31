# M04 · 工具调用与权限

[架构索引](../README.md) · [接口](../../api-contract.md) · [验收](../../acceptance.md)

![工具调用与权限](../diagrams/tools.png)

## 入口与权限

|主体与入口|用例或工具|读写边界|
|---|---|---|
|研究者 HTTP / CLI|图调用 evidence.search、evidence.fetch|固定范围读原文和索引，写会话|
|分析员|run.query、forecast.predict、compare.conditions、stability.describe|只读可见切片，写结果、工件与领域回执|
|评分员|forecast.score|只读非封存目标与冻结预测，另写评分|
|读者 GET|来源、PDF、会话、工件、trace|直接读受限投影，记访问，不启动图|
|核验员 POST|provenance.verify|固定目标，写报告和回执|
|人工操作员 POST|review|写 human_reviews 和恢复事件，图与 runner 无权调用|
|上传者、管理员|登记、parse、run.ingest、重建与备份|记作业日志，只有发布服务能切换指针|
|见证下的 runner|单题投递和隔离评分|只写评测域|

## 调用契约

注册项固定名称、版本、入出模型、权限、副作用、超时与重试上限。传 task_id、step、attempt、资源引用、快照、参数与剩余时间，返回结果引用、warnings、receipt_id 或类型化错误。不得传任意路径、SQL、代码、网络地址或身份。

检索默认 20 秒，核验 120 秒，受父任务剩余预算约束。只读瞬态故障最多重试一次，权限和参数错误不重试。写入先查幂等键，未知提交结果先对账。每次尝试按 [M06](06-provenance-receipts.md) 留痕。

## 入口清单与单一所有者

逐条路由映射由[接口表](../../api-contract.md)的授权与审计列维护。问答 CLI 借用问答用例，运行导入 CLI 只调用 run.ingest。普通单轮由检索服务对所有改写合并后重排一次，图不得二次重排；只允许针对缺口增加一轮。读者与人工入口不得将凭证传给图。
