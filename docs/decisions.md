# 架构决策及规范归属

同一对象只在一处定义。修改时同步契约模型、使用案例、实现表、图与验收。评审编号见[复验矩阵](review-matrix.md)。

|决策|选择与理由|规范|
|---|---|---|
|D-001|单机受控项目，离线发布与在线问答分权，避免请求改变语料|[整体架构](architecture/overall.md)|
|D-002|文件按字节去重，许可按关联；解析、切块、证据分别定键，允许重切块后回查|[M08](architecture/functional/08-data-and-contracts.md)|
|D-003|双路索引按一个清单切换，保留历史快照，接受额外磁盘开销|[M02](architecture/functional/02-literature-evidence.md)|
|D-004|检索服务负责选证和条件判断，模型只规划与归纳。保留原文回退和冲突|[M10](architecture/functional/10-rag-pipeline.md)|
|D-005|图负责分支与恢复，读接口、复核和管理独立鉴权|[M03](architecture/functional/03-runtime-session.md)、[M04](architecture/functional/04-shared-tools.md)|
|D-006|HTTP 字段和错误统一生成，新增会话列表以支持历史读取|[HTTP](api-contract.md)|
|D-007|业务回执与观测解耦，人工裁决追加，避免重写历史|[M06](architecture/functional/06-provenance-receipts.md)|
|D-008|先封存输出再连接标注，禁止按留出结果选模型|[M07](architecture/functional/07-evaluation.md)|
|D-009|独立实验数量限制结论强度；表征与预测分开，模型无需胜出|[研究边界](roadmap.md)、[M05](architecture/functional/05-numeric-analysis.md)|
|D-010|Flint 展示确定性工件，浏览与重算分离，评分固定修订|[M09](architecture/functional/09-view-artifacts.md)|
|D-011|阶段门和例外集中管理，研究结论与产品验收分开|[阶段验收](phased-acceptance.md)|
