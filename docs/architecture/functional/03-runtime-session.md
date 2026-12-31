# M03 · 会话与人工中断

[架构索引](../README.md) · [接口](../../api-contract.md) · [验收](../../acceptance.md)

![会话与人工中断](../diagrams/runtime.png)

## 三个独立状态

FastAPI 和 CLI 共用问答用例。LangGraph 负责路由、补查、预算、中断和停止。M10 持有检索逻辑。默认单次最多 8 个原子 claim，超额保留已验证部分并列出未覆盖要点。thread_id 等于 session_id，独立 checkpoint 存引用和步骤，业务事务决定事实。

|维度|转换|
|---|---|
|execution_state|queued → running → succeeded 或 failed。running 可转 waiting_review，认领后回 running，超期转 expired，取消转 cancelled。终态不可改|
|answer_status|无结果时 null。完成时 answered、partial、evidence_only、insufficient_evidence 或 insufficient_data|
|review_state|unreviewed → pending → human_verified、disputed 或 rejected。异议追加后重新投影|

## 恢复协议

持久化 task_id、interrupt_id、目标版本、deadline、state_version、快照和剩余预算，保存检查点后返回 202。中断裁决请求按主体和 request_id 查重，同键同体复用，异体 409。同一事务核对权限、待办、版本和期限，条件更新只允许一个决定者成功，同时追加复核、回执与恢复事件。否决仅恢复到说明限制的步骤。

消费事件先查步骤日志与副作用键，提交后确认。丢失 checkpoint 仅从持久输入和确认步骤重建，无法证明一致则 failed。测试并发相反审批、双击、过期、提交后崩溃与快照丢失。

## 意见与执行权

review 的 resolve 操作必须绑定未超期待办。竞争失败返回 409，不生成第二个恢复事件。另一位复核人可以用新 request_id 走 annotate，对同一冻结对象追加独立意见；该操作不认领、不恢复，也不能代替待办审核。相反意见把投影设为 disputed，原决定和后继操作可追溯。裁决争议须新建带理由的人工任务。两种写入都要求独立人工凭证。
