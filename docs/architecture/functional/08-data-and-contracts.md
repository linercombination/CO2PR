# M08 · 数据身份与版本

[架构索引](../README.md) · [接口](../../api-contract.md) · [验收](../../acceptance.md)

![数据身份与版本](../diagrams/data.png)

## 规范序列化与身份

本页是唯一键规范。H 为 SHA-256 小写完整十六进制。文件直接散列字节，引文按原始 UTF-8，无换行或 Unicode 规范化。复合键 H([域名,版本,…字段]) 使用 UTF-8、无 BOM、无空白、按 Unicode 码点排序对象键、数组保序、整数十进制，非整数按无指数、无尾零的十进制字符串，负零归零。禁止 NaN、重复键。null 和缺失不同。业务 ID 用类型前缀和完整摘要，事件 ID 由服务端分配且不可复用。

|对象|主键与不可变输入|
|---|---|
|sources、artifacts|source_id 为登记身份，work_id 聚合作品。sha256 只标识字节，文件表只记媒体、大小、存储引用|
|source_artifacts|association_id = sa_ + H([association,1,source_id,sha256,role,version])。许可、附件键、原定位和外发策略随关联版本，当前访问还须通过撤权检查|
|metadata_assertions|assertion_id，关联作品、字段、值、依据、核验状态、人、时间与版本|
|parse_recipes、parse_attempts|recipe_id 含解析器版本、权重、预处理和配置摘要。attempt_id 每次唯一，失败仅留尝试与回执|
|parse_version|parse_id = p_ + H([parse,1,sha256,recipe_id,结果清单摘要])。成功才发布，同配方不同结果并存|
|parse_units、chunks、chunk_units|unit_id 固定解析和单元序号。chunk_uid = ch_ + H([chunk,1,parse_id,切块版本,有序单元及区间])。映射以块和 ordinal 唯一|
|evidence_span、chunk_evidence|evidence_id = ev_ + H([span,1,parse_id,locator,定位对象,起点,终点,quote_sha256])。块与证据多对多，重切块不改精确证据|
|corpus_snapshots、jobs|snapshot_id 覆盖允许关联、元数据、解析、切块、两路索引与模型清单。job_id 记录任务键、租约、截止与尝试|
|sessions、claims、citations|session_id 固定快照和实际范围，claim_id 属于会话。citation_id 绑定 claim、证据、实际关联、支持组、关系及顺序，禁止跨范围外键|
|tasks、step_log、tool_calls、receipts、human_reviews|task_id 关联中断与状态版本，步骤键在任务内唯一，尝试和回执追加。人工决定按主体与 request_id 唯一|
|science_run、science_series、science_observation|一次物理运行一个 run_id，独立信号一个 series_id。observation_id 绑定序列、文件 SHA、表、物理行、列、映射版本。保留原值、规范值、单位、time_s、known_s、可用依据、事件与 QC|
|experiment_evidence|run_id、可选 series_id、evidence_id、association_id、图表或条件段、relation、支持或冲突、审核人及版本。仅经核对才连接文献与计算|
|output_artifacts|复合主键 artifact_id、revision，保存类型、schema_version、data、spec、provenance、交互定义、限制和 M09 摘要|

## 原文坐标

页号从 1 开始，字符使用原始单元内 Unicode 码点零起半开区间。原文、检索规范文本和可逆偏移映射分存。PDF 坐标为旋转校正后 CropBox 左上原点，向右向下，单位 pt，保存转换矩阵。页定位需页号，单元、公式和图注另需 unit_id，表格另需行列和表号，图片需像素区域，源表需表名与单元格。缺框降级到页，不声称精确高亮。OCR 标记转录和区域图。跨页或单元拆原子，禁止拼引文。

## 发布与恢复

SQLite 开外键与 WAL，meta 保存 schema_version 和当前指针。FTS5 的 chunks_fts 与 FAISS 在同一允许集合离线构建，按块键稳定排序。核对键集合、内容哈希、向量维度、映射与样本查询后一次事务切换。current_parse_id 从快照投影。读者固定至结束，失败保留旧指针。索引可重建，不在请求内修复。

迁移按[迁移说明](../../implementation/migrations.md)。项目库、独立检查点、上传副本与索引清单分开备份，原件不进 BLOB。换机按根和附件键重绑，逐件复核 SHA，失败保持断链。用 integrity_check、foreign_key_check、引用回放和恢复演练验收。

## 定位对象与支持关系

定位对象按类型编码。unit 为 unit_id；page 为页号；table_cell 为 [unit_id,表号,行,列]；图片为 [图号,像素区域]；源表为 [表名,物理行,列]。正文断词和跨行规范化须保存每段原文的起止偏移，同一检索词可能映到多个原始区间。非连续引文拆条，quote_sha256 按各自原文重算。缺精确框时框核验记 not_checked。

chunk_evidence 以 (chunk_uid,evidence_id) 为键。每个支持组绑定一个要点及实验身份，组内成员以 (group_id,evidence_id,association_id,relation) 去重，必须能按顺序回放表头、值与脚注。链接应验证证据解析的文件摘要等于实际来源关联的摘要。
