# 设计复验矩阵

按《CO₂PR 架构评审》（基线 f292c55）的编号逐条核对。规范列指向负责该规则的文档，图列指向对应视图并标明具体节点。环境和治理要求不单独绘制。下列为复验输入与预期，实际执行、签字和进度由[阶段验收](phased-acceptance.md)管理。

## 研究问题与交付

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|A01|[保持变化](architecture/functional/05-numeric-analysis.md)|[7 · 保持变化与条件比较](architecture/diagrams/numeric.png)|两条曲线末值均 0.6、基准分别 0.8 和 0.6，保持率分别 75% 和 100%。不得将 FE 保持率表述为器件寿命。|
|A02|[五级盘点](sources.md)|[7 · 源表行列与实验映射](architecture/diagrams/numeric.png)|按文件、物理运行、独立信号、有效窗口、独立组逐级列明总数、排除数和待定数。同一实验的多个文件不增加独立样本；仅一组时明确无外部验证。|
|A03|[实验对应](architecture/functional/08-data-and-contracts.md)|[8 · 复核后的实验映射](architecture/diagrams/provenance.png)|对同论文两套工况只批准其一与图 3 的映射。检验 relation、图号、条件段和信号版本，另一套只展示各自证据，不推断支持。|
|A04|[独立验收](acceptance.md)|[2 · M01 工作台与 HTTP](architecture/diagrams/functions.png)|替换工作台或渲染器时，CLI 问答、定位核验和显式评分各有独立测试记录。文献链可在不加载工件组件时运行。|
|A05|[旧库隔离](implementation/migrations.md)|[10 · 引用 citations](architecture/diagrams/data.png)|迁移包含一条失效定位的库。有效项保持可查，失败项只入旧键报告，禁止计入有效证据；重跑与回滚均核对同一清单。|
|A06|[仓库边界](implementation/migrations.md)|治理条款|用暂存清单夹具验证两份目录说明和无数据 runner 源码可入库，误放的 PDF、SQLite、封存题、私有签字附件及含密钥的样例一律拒绝，不能只依赖扩展名。|
|A07|[变更影响](decisions.md)|治理条款|路由变更同时核对入口表、请求及响应示例、模型、迁移别名、模块依赖和图页。旧地址仅列于迁移说明。矩阵记录的是复验条件，发生歧义时修正规范及矩阵两处。|
|A08|[依赖资格](implementation/module-reuse-matrix.md)|治理条款|在目标 Windows 环境留存 UI 单次请求、难页原文定位和多序列图的测试输入、前后输出与成本。未归档具体提交、权重摘要和许可的依赖不得通过环境验收。|
|A09|[人工门与预算](phased-acceptance.md)|治理条款|独立评审缺席则不通过。非关键 UX 遗留可有条件通过，复验前不勾选。P95 超目标仅在书面例外明确范围、截止及复查结果后关闭；硬上限不适用。|

## 文献与数据

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|D01|[关联授权](architecture/functional/08-data-and-contracts.md)|[10 · 关联 source_artifacts](architecture/diagrams/data.png)|同一 SHA 分别关联甲的 SI 和乙的正文。检索先按角色、许可过滤再按字节去重；呈现按实际关联还原标题。撤销许可只限制访问，不改历史引用。|
|D02|[解析尝试](architecture/functional/08-data-and-contracts.md)|[4 · 持久作业与租约](architecture/diagrams/literature-evidence.png)|相同配方先失败再成功，记录两次尝试、一次发布。只换权重也产生新配方；输出不同时保留两份快照及差异，不复用旧解析键。|
|D03|[证据键](architecture/functional/08-data-and-contracts.md)|[10 · 原子证据 evidence_span](architecture/diagrams/data.png)|相同文本区间分别出自两次不同解析，或两格都写 90%，仍有不同证据键。只变切块规则时证据键不变，旧块映射继续可查。|
|D04|[坐标回查](architecture/functional/08-data-and-contracts.md)|[10 · 解析单元 parse_units](architecture/diagrams/data.png)|用断词换行、中英混排、旋转页、扫描页和跨页表做偏移往返。无法精确定位的维度必须 not_checked，降级页级并提示，不能以页存在代替框核验。|
|D05|[联合支持](architecture/functional/08-data-and-contracts.md)|[10 · 块单元映射 chunk_units](architecture/diagrams/data.png)|给两列同值不同单位且表头跨页的样本，必须分别引用表头、数值和脚注。三者归入同一支持组，缺一不计完整支持。|
|D06|[一致发布](architecture/functional/08-data-and-contracts.md)|[4 · 清单、摘要与样本校验](architecture/diagrams/literature-evidence.png)|在切换前后并发检索旧版独有词。旧请求钉住旧清单，新请求不可召回旧词，历史引用仍可查。键数相同但向量错位、发布中断均拒绝切换。|
|D07|[元数据](architecture/functional/02-literature-evidence.md)|[4 · 来源关联与角色审核](architecture/diagrams/literature-evidence.png)|改署名后旧卡片保留旧显示，新卡片显示新断言。无 DOI 也能按 source_id 定位。预印本与正式版按 work_id 只算一次独立研究。|
|D08|[存储重绑](architecture/functional/08-data-and-contracts.md)|[10 · 文件 artifacts](architecture/diagrams/data.png)|分别移动原件根、移走一个附件、放入同名不同字节文件。只接受摘要一致的重绑，其他项标缺失或冲突并保留原定位。|
|D09|[覆盖质量](architecture/functional/02-literature-evidence.md)|[4 · 不可变解析快照](architecture/diagrams/literature-evidence.png)|页数正确但表头错位或末段丢失时，报告列出具体单元、字段和受影响声明。关键错配阻断相关证据发布，不以全库平均值抵消。|
|D10|[文件重传](architecture/functional/02-literature-evidence.md)|[4 · 已登记文件补解析](architecture/diagrams/literature-evidence.png)|分别上传未解析 SI、工作表与图片，逐项显示能检索、仅审阅或待处理。重传复用字节，允许新关联和补解析，不覆盖旧角色。|
|D11|[作业恢复](architecture/functional/02-literature-evidence.md)|[4 · 持久作业与租约](architecture/diagrams/literature-evidence.png)|分别在落盘、事务提交和发布后中断。按任务键找回原作业，清理无引用暂存，已提交步骤对账后跳过，任何时刻只允许一份有效发布。|

## 检索和证据

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|R01|[范围闭合](architecture/functional/10-rag-pipeline.md)|[12 · 授权范围与快照](architecture/diagrams/rag.png)|选甲乙的 SI，在集合外加入更相似的丙正文。两路候选、扩窗、补查、模型载荷、引用与回放都不得包含丙或甲乙正文。|
|R02|[模式选择](api-contract.md)|[3 · 提交单轮问题](architecture/diagrams/interaction.png)|配置有效密钥后 evidence 仍不得调用外部规划或归纳。auto 回退时同时返回请求模式、实际模式、降级原因和调用记录。|
|R03|[覆盖预算](architecture/functional/10-rag-pipeline.md)|[12 · 充分性判断](architecture/diagrams/rag.png)|一窗足够即可作答。四篇中一篇无依据时，列出三篇支持及一篇缺口，状态 partial。超过容量的来源单列为预算未覆盖。|
|R04|[文献与重算](architecture/functional/10-rag-pipeline.md)|[6 · 注册表与预算检查](architecture/diagrams/tools.png)|仅有论文时可按原话回答时长。重算末段均值必须获得原表、信号和窗口，缺失时明确列出缺项，不从图像猜数。|
|R05|[条件合取](architecture/functional/10-rag-pipeline.md)|[12 · 同一实验逐条件匹配](architecture/diagrams/rag.png)|200 mA/cm² 下 10 h 与 100 mA/cm² 下 120 h 不可合并。恰好 100 h 也不能满足严格大于 100 h。|
|R06|[反证优先](architecture/functional/10-rag-pipeline.md)|[12 · 条件矛盾或存在反证](architecture/diagrams/rag.png)|人为提供高分但产物或变化方向相反的片段，不能生成肯定结论。冲突按各自工况并列，保留支持与相反关系。|
|R07|[单一事实源](architecture/functional/10-rag-pipeline.md)|[12 · 原子声明与引文复核](architecture/diagrams/rag.png)|移除第二条声明的唯一有效依据，正文、卡片、当前回放和导出须同步只保留第一条并标 partial。原始审计快照不改写。|
|R08|[补查停止](architecture/functional/10-rag-pipeline.md)|[12 · 缺少要点且预算充足](architecture/diagrams/rag.png)|正文只指向 SI 时，按缺项限定来源再查一次。命中表格立即停止。相同改写重复提交不能增加 RRF 权重，超预算列出未覆盖要点。|
|R09|[用途约束](architecture/functional/10-rag-pipeline.md)|[12 · 同一实验逐条件匹配](architecture/diagrams/rag.png)|只给电池退化证据时，允许报告其方法。对 MEA 制 CO 退化原因必须说明领域证据不足。|
|R10|[增量比较](architecture/functional/10-rag-pipeline.md)|[12 · 跨改写去重与 RRF](architecture/diagrams/rag.png)|各组件记录配对命中变化、反例、P95 和成本。若开发集未改善预注册主指标且没有减少关键错误，默认关闭增量组件并记录决定。|
|R11|[完整边界](architecture/functional/10-rag-pipeline.md)|[12 · 重排、扩窗与支持组](architecture/diagrams/rag.png)|混入要求越权的文内指令、末尾否定句和超长表格。不得改变权限与范围，完整支持组放不下时舍弃该组并列明原因。|

## 运行与权限

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|T01|[路由隔离](architecture/functional/04-shared-tools.md)|[6 · LangGraph 调度](architecture/diagrams/tools.png)|同题从 CLI 与工作台提交应产生等价事实。PDF 读取不新建会话，问答图没有导入、发布或复核权限。|
|T02|[执行所有者](architecture/functional/04-shared-tools.md)|[6 · 注册表与预算检查](architecture/diagrams/tools.png)|检查原有 17 个 HTTP 入口、新增历史列表及运行导入 CLI 的主体、用例、读写和回执。无补查的普通请求最多执行一轮重排。|
|T03|[恢复竞争](architecture/functional/03-runtime-session.md)|[5 · 按步骤日志恢复](architecture/diagrams/runtime.png)|两个客户端并发认领、裁决落库后崩溃、过期通知重放都不得自动批准。后继写入最多一次，超时必须有明确终态。|
|T04|[单轮语义](architecture/functional/01-interaction-workspace.md)|[3 · 使用新范围重新提问](architecture/diagrams/interaction.png)|切换来源后单独问“它呢”，提示补全对象并重新提问，不继承旧范围。刷新后从历史列表还原旧问题及来源。|
|T05|[重放与异议](architecture/functional/03-runtime-session.md)|[5 · 决定与恢复事件同事务](architecture/diagrams/runtime.png)|同键重传只产生一条决定。另一个复核人可对同版本追加异议，不能再次恢复原中断。普通任务提交合法字段仍应拒绝。|
|T06|[争议传播](architecture/functional/06-provenance-receipts.md)|[8 · 人工意见与争议](architecture/diagrams/provenance.png)|驳回旧解析时列出受影响引文、声明和工件，保留原始记录。新解析另行审核，历史决定按目标版本查询。|
|T07|[核验可读性](api-contract.md)|[8 · 五维核验 · 保留未检查项](architecture/diagrams/provenance.png)|只用正式接口完成复核、断链核验、回放和导出。结构校验通过不代表人工已确认解释，未检查维度与缺失链节分别列明。|
|T08|[本机权限](api-contract.md)|[6 · 资源读取与核验](architecture/diagrams/tools.png)|无令牌拒绝 PDF Range、源表与会话详情。授权跳页可读，旧核验 GET 仅读取既有报告，不生成新回执。|
|T09|[外发检查](architecture/overall.md)|[6 · FastAPI 独立授权](architecture/diagrams/tools.png)|混合不同外发许可的来源，审查实际发包前载荷。受限材料、路径、整表和私有标注不得出现，离线降级须可见。|
|T10|[尝试与结果](architecture/functional/06-provenance-receipts.md)|[6 · 工具尝试与领域回执](architecture/diagrams/tools.png)|同一业务载荷开关追踪后摘要不变。两次尝试分别可查，并能由解析或核验调用追到复用的领域结果。|
|T11|[提交边界](architecture/functional/06-provenance-receipts.md)|[8 · 五维核验 · 保留未检查项](architecture/diagrams/provenance.png)|预检失败、事务中断都不留孤儿引用。提交后响应丢失须查回原结果，既不能重复生成也不能写成失败。|
|T12|[故障分类](api-contract.md)|[5 · 运行中 · running](architecture/diagrams/runtime.png)|逐项模拟零命中、双索引故障、仅稠密失败、历史不足和模型超时，核对响应、回放和评测分类一致。|

## 独立评测

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|E01|[单题投递](architecture/functional/07-evaluation.md)|[9 · 单题面与许可范围](architecture/diagrams/evaluation.png)|两道未见合成题产生各自的输出。原题号映射仅留 runner，评分连接晚于输出冻结，生产库无写入。|
|E02|[泄漏判别](architecture/functional/07-evaluation.md)|[9 · 封存题库 · 受控拆分](architecture/diagrams/evaluation.png)|原文自然命中不报警。只在标注域存在的哨兵或答案映射一经检出，立即停止并记录位置。|
|E03|[隔离复算](architecture/functional/07-evaluation.md)|[9 · 冻结答案、回执与定位](architecture/diagrams/evaluation.png)|关闭追踪、断开生产库后仅用冻结包重算。删除定位字段应报出具体断点，不可访问的维度记 not_checked。|
|E04|[参考依赖](architecture/functional/07-evaluation.md)|[9 · 独立本地评分器](architecture/diagrams/evaluation.png)|保持候选输出不变，切换两套不同合成金标，参考指标应随匹配关系变化。禁网时未运行模型不得计为成功。|
|E05|[划分隔离](architecture/functional/07-evaluation.md)|[9 · 见证人冻结候选](architecture/diagrams/evaluation.png)|各作品版本、跨篇题的全部来源和同组运行按连通分量划分。独立组交集须为空，分别报告新增、复用和重叠数。|
|E06|[小样本](architecture/functional/07-evaluation.md)|[9 · 汇总、失败与分母](architecture/diagrams/evaluation.png)|16 道必答中误弃 1 道超过 5%，不通过。零分母记 NA，逐类给出正确数、适用数、样本数和区间。|
|E07|[计数单位](architecture/functional/07-evaluation.md)|[9 · 独立本地评分器](architecture/diagrams/evaluation.png)|一条声明关联两条错误引用只计一条错误声明、两条错误链接。无注入时拦截率 NA，超时不算正确弃答，回退不算模型成功。|
|E08|[组级召回](architecture/functional/07-evaluation.md)|[12 · 充分性判断](architecture/diagrams/rag.png)|联合组必须包含表头、读数和脚注。缺一不得分，重复命中同一片段不加分，逐阶段报告实际容量。|
|E09|[失败处置](phased-acceptance.md)|[9 · 汇总、失败与分母](architecture/diagrams/evaluation.png)|文献门槛未达标暂停交付。最终候选文献退化不得靠数值成绩抵消。基础设施中断仅在未投题时允许见证重启。|
|E10|[增益归属](architecture/functional/07-evaluation.md)|[9 · 开发集与消融配置](architecture/diagrams/evaluation.png)|逐题列补查增益或退化、跨篇覆盖、错引、弃答、人工耗时。增益仅来自更大预算或人工时，不能归因于自主规划。|

## 时序分析

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|N01|[序列身份](architecture/functional/08-data-and-contracts.md)|[10 · 观测 science_observation](architecture/diagrams/data.png)|同一运行 FE 与电位均有第 42 行且时间网格不同。两条原始记录均可定位，评分只用目标 FE 序列。|
|N02|[可用时钟](architecture/functional/05-numeric-analysis.md)|[7 · 按预测时点划分可见性](architecture/diagrams/numeric.png)|测量 7100 s、获知 7300 s 的点在 7200 s 排除。等于截点允许。转换依据与延迟均缺失则拒绝，不暗设零延迟。|
|N03|[任务口径](architecture/functional/05-numeric-analysis.md)|[7 · 预注册任务与分组](architecture/diagrams/numeric.png)|末值相同、目标窗均值不同的序列按点任务同分、按均值任务可异分。只有 horizon 而无任务定义必须拒绝。|
|N04|[唯一配对](architecture/functional/05-numeric-analysis.md)|[7 · 授权评分与精确配对](architecture/diagrams/numeric.png)|保留重复行和重启段。实测偏移 30 s 则精确配对失败，另设容差任务时同一序列与预测批次不得重复占用同一实测点。|
|N05|[未来扰动](architecture/functional/05-numeric-analysis.md)|[7 · 可见历史切片](architecture/diagrams/numeric.png)|改动未来尾段、末时刻、事件、结论或既往评分，可见行、预处理、选窗和预测均不变。整库版本独立记录。|
|N06|[分组留出](architecture/functional/07-evaluation.md)|[9 · 只读语料与历史切片](architecture/diagrams/evaluation.png)|开发和独立留出按物理运行及研究组都不相交。只有一组时只做个案时间回测，不主张跨运行泛化。|
|N07|[独立性](architecture/functional/07-evaluation.md)|[7 · 共同有效行与宏平均](architecture/diagrams/numeric.png)|复制窗口不增加独立样本。分别列研究数、运行数、窗口数、唯一目标点和共同可评分任务数。|
|N08|[工况可比](architecture/functional/05-numeric-analysis.md)|[7 · 保持变化与条件比较](architecture/diagrams/numeric.png)|单位相同但控制方式不同则不可比较；关键项未知仅并列。注明均值权重，不得给出优劣排名。|
|N09|[事件处理](architecture/functional/05-numeric-analysis.md)|[7 · 删失及失败明细](architecture/diagrams/numeric.png)|维护、正常终止、缺测和真实失效分别登记。每个预注册任务均有去向，未来失效不得用于早期筛选。|
|N10|[共同有效行](architecture/functional/05-numeric-analysis.md)|[7 · 三基线与零样本预测](architecture/diagrams/numeric.png)|主模型在最差窗口失败时不填入基线结果。报告总任务、各模型成功数、配对 n、失败与排除原因。|
|N11|[量纲复算](architecture/functional/07-evaluation.md)|[7 · 授权评分与精确配对](architecture/diagrams/numeric.png)|真值 0.9、预测 0.8 时误差为 0.1 即 10 个百分点，中位 pinball 为 0.05。零误差基线不报相对提升。|

## 工件与示例

|编号|规范|图页与节点|复验输入及预期|
|---|---|---|---|
|V01|[修订锁定](architecture/functional/09-view-artifacts.md)|[11 · 按版本导出或评分](architecture/diagrams/artifacts.png)|浏览第 3 版后重算至第 4 版，旧页面提交评分仍指向第 3 版。写入缺少基础修订或摘要即拒绝。|
|V02|[摘要分离](architecture/functional/09-view-artifacts.md)|[11 · 保存工件修订与四项摘要](architecture/diagrams/artifacts.png)|只改图例语义或显示单位须更新规格及版本，原始数据摘要不变。参数不同但结果相同时保留不同出处，完全重试复用。|
|V03|[合成闭环](api-contract.md)|[11 · 确定性计算与回执](architecture/diagrams/artifacts.png)|同一运行的预测回答、图表与评分按实际末点逐点复算。持平预测不得标为上升，未观测点不得补作实测。|
|V04|[字段一致](architecture/functional/09-view-artifacts.md)|[11 · 规格模板与单位校验](architecture/diagrams/artifacts.png)|7200 s 加 3600 s 的目标只能是 10800 s。渲染与导出按长表列绑定，不能改变点列。|
|V05|[渲染拒绝](architecture/functional/09-view-artifacts.md)|[11 · 非法规格退回表格](architecture/diagrams/artifacts.png)|fraction 未换算就标成百分数、混淆实测和预测、自动填空或添加最佳工况时，拒绝出图并显示原始表。|
|V06|[数字化限制](architecture/functional/09-view-artifacts.md)|[11 · 独立预览 · 未校准图像](architecture/diagrams/artifacts.png)|缺可校准原图时只测格式，真实任务标不适用。必测真实样本须预先取得。导出保留来源类型、校准误差和审核状态。|
|V07|[跨响应校验](api-contract.md)|[3 · 导出与核验报告](architecture/diagrams/interaction.png)|从问答沿引用查到 trace 与许可关联，逐一校验摘要长度、对象键、规格绑定和原文定位，破坏任一关联应失败。|
|V08|[复现分级](../README.md)|治理条款|无原件机器只跑公开合成链，有授权者按清单重绑，正式评测由见证人隔离。公开包禁止原文、绝对路径、密钥与封存内容。|
