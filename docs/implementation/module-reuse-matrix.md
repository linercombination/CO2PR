# 依赖、许可与离线验证

验收环境为每项建立锁定记录，包括上游地址、版本或提交、包和权重 SHA、许可证全文路径、归属声明、再分发范围、离线缓存、平台与测试结果。代码和权重分别核验。缺版本或授权证据时不得声称可复现、可分发或已兼容。以下为选型和替换验证要求，具体版本由环境锁文件提供。

|上游或组件|复用与二开范围|离线样例与失败处理|替换后复验|
|---|---|---|---|
|Open Notebook|保留前端归属，改来源、聊天与渲染适配|本地静态资源打开引用；失败保留 CLI|全工作台 UAT|
|FastAPI、Pydantic|鉴权、类型、OpenAPI；业务权限自研|合成请求和 Range，契约不符阻断|全部 HTTP 案例|
|LangGraph|图、中断与独立检查点|断电恢复，无法证明一致则终止|幂等与审批|
|MinerU、Poppler|本地独立解析环境及权重|双栏、扫描、公式，失败另建回退配方|定位、覆盖、召回|
|SQLite FTS5、FAISS|索引与事务，快照发布自研|断网重建，失败保留旧版|范围和排名|
|BAAI bge-m3、bge-reranker-v2-m3|本地权重，条件判断自研|中文、单位，缺权重标明 BM25 降级|全量开发检索对照|
|DeepSeek|可选规划与归纳，权限和校验自研|断网摘录|模式、越权和弃答|
|LangSmith、Ragas|开发追踪与评估，自定义证据指标|禁外发后本地报告|隔离探针和指标分母|
|Chronos|一个冻结零样本权重|本地手算序列，失败记缺失|全部基线配对|
|Flint|模板渲染，修订和摘要自研|多序列、区间与导出，失败退表|七类工件及导出|

保留上游 LICENSE、NOTICE、修改说明和模型卡。云端依赖另记录服务条款、模型标识、调用日期及允许字段。替换改变候选时遵循[封存规则](../architecture/functional/07-evaluation.md)。

## 环境证据格式

每个候选环境按组件分别填写 component、upstream、version_or_commit、package_sha256、weights_sha256、license_ref、notice_ref、offline_cache、platform、case_id、result_ref、fallback、rerun_scope。无模型权重的项目注明不适用；缺值不得用推测的版本补齐。公开合成契约检查使用 Pydantic 2.14.4。环境签字记录须能回查真实锁文件与许可副本。
