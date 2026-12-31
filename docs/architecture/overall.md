# 整体架构（最终目标）

日期：2026-12-31  
定位：**最终目标架构**，作为开发、评审与验收的依据；验收条件与风险见 [../acceptance.md](../acceptance.md)。
范围：整个 CO₂RR 科研智能体——交互与入口、FastAPI、LangGraph Runtime、功能服务、共用工具、数据/存储、输出/寻踪、评测隔离。

> 实施优先级（非进度）：首期先交付 NotebookLM 类文献证据问答（P0–P6），时序预测与 View Artifact 后置（P7–P8）；终态架构与验收条件不裁剪。当前 v2 22 表目标将随 P7 run+series 数据契约修订（首期只建 18 张文献/共享表）。

## 1. 系统定位

**混合式科研智能体**：Agent 负责理解请求、组织证据、编排工具与汇总；确定性程序负责校验、检索、重排、单位/数值计算、模型推理与回执；LLM 只在受约束的节点中做 query planning 与 evidence-grounded synthesis。

最终产品覆盖两条主线：

1. **文献证据问答**：146 篇已核验文献（可扩展 SI/源表）→ MinerU 结构解析 → 混合 RAG → 带页码/原文引用的回答 → trace/verify；
2. **数值/时序**：运行/观测库 → 基线/基础模型预测与条件比较 → View Artifact 交互图/表 → 显式评分与 sealed 评测。

## 2. 设计原则

1. **原件是事实源，解析/索引是可重建派生层**：PDF/SI/源表只读；解析/向量/索引可重建；引用回查原件 SHA。
2. **单一 Runtime**：Open Notebook/CLI/未来 API 都经 FastAPI → LangGraph；功能经共用工具访问数据；不绕过证据链。
3. **确定性优先、模型受约束**：检索/融合/重排/数值/校验由确定性代码完成；LLM 只做 query planning 与给定证据的归纳；不选证据、不算数值、不读真值。
4. **证据/真值隔离**：文献证据、数值观测、评测真值分域；sealed truth 运行时不可读；测试集只评不调参。
5. **可回查/可复现**：claim→citation→evidence_span→parse→SHA→source；回执固定版本/参数/哈希；LangSmith trace 关联本地 receipt。
6. **混合存储**：结构化记录/索引/会话进 SQLite（+ FAISS 向量），大原件进文件系统；不把 PDF 当 BLOB 塞库，也不把元数据散成多套文件。
7. **复用/二开**：外围用开源（Open Notebook、MinerU、LangGraph、LangSmith、Ragas、bge-m3、Flint）；核心证据链/评测/数值防泄漏/领域规则自研。
8. **非商业毕设**：开源许可不构成主要障碍；保留归属/许可证声明；不把整篇 PDF/真值外发。

## 3. 整体架构图

![整体架构](diagrams/overall.png)

**图解读**：整体图按 L1 至 L6 自上而下阅读：Open Notebook UI 与 CLI 经 FastAPI 进入 LangGraph Runtime，Runtime 调度 M01–M10 功能模块，再经确定性工具访问数据与隔离边界。入口链路以箭头表示，LangSmith 仅作旁路观测，sealed 真值位于运行时不可读的隔离域。功能模块、工具与存储之间的调用关系由分层位置表达，不逐条连线，因此本图是压缩后的分层总览。图中不展开字段、参数与错误码，相关细节见正文各节。

```mermaid
flowchart TB
  subgraph L1["L1 交互与入口"]
    UI["Open Notebook 二开 UI（Next.js/React）<br/>notebook/source/chat · citation · PDF 跳页 · trace/verify · ArtifactRenderer"]
    CLI["CLI（保留）"]
  end
  subgraph L2["L2 后端与 Runtime"]
    API["FastAPI 后端<br/>/api/ask · /api/session · /api/trace · /api/verify · /api/sources · /api/artifacts · /api/review · /pdf/<sha>"]
    LG["LangGraph Runtime<br/>Session Manager · plan_query · route · tools · synthesize · validate · persist"]
    CK["Checkpoint SQLite<br/>thread_id = session_id"]
    LS["LangSmith<br/>trace · dev experiments · dashboards"]
  end
  subgraph L3["L3 功能服务"]
    LIT["文献/证据服务<br/>MinerU · parse_units · evidence_span"]
    RAG["RAG 检索问答<br/>FTS5 + bge-m3/FAISS + RRF + reranker"]
    NUM["数值/时序<br/>run store · 基线/基础模型 · 比较/评分"]
    ART["View Artifact<br/>Flint chart · table · form · timeline · digitized"]
    PROV["寻踪/核验<br/>trace · verify · receipts"]
    EVAL["独立评测<br/>LangSmith + Ragas + sealed"]
  end
  subgraph L4["L4 共用本地工具"]
    T1["source.* · evidence.* · provenance.*"]
    T2["run.* · forecast.* · compare.* · artifact.*"]
  end
  subgraph L5["L5 数据与存储"]
    DB[("SQLite 项目库<br/>sources/artifacts/parse_units/evidence_span<br/>sessions/claims/citations/receipts<br/>science_run/observation/output_artifacts")]
    FTS["FTS5（BM25）"]
    FAISS["FAISS（bge-m3 向量，可重建）"]
    FS["原件文件<br/>Zotero 路径只读 / data/sources 上传副本"]
    SEALED["evals/sealed<br/>真值/人工标注（独立，运行时不可读）"]
  end
  EXT["Zotero（只读 metadata） · DeepSeek（可选 query planning/synthesis）"]
  UI --> API
  CLI --> API
  API --> LG
  LG --> CK
  LG --> LIT
  LG --> RAG
  LG --> NUM
  LG --> ART
  LIT --> PROV
  NUM --> PROV
  RAG --> T1
  LIT --> T1
  NUM --> T2
  ART --> T2
  PROV --> T1
  T1 --> DB
  T2 --> DB
  DB --> FTS
  DB --> FAISS
  T1 --> FS
  LG -. trace .-> LS
  EVAL --> SEALED
  LG --> EXT
```

## 4. 分层职责

| 层 | 职责 | 最终实现 |
| --- | --- | --- |
| L1 交互与入口 | NotebookLM 式工作台；引用/PDF/工件展示；CLI 保留 | Open Notebook fork（Next.js/React）；ArtifactRenderer（Flint/表格/表单/时间线/证据卡）；不持有 RAG/事实源 |
| L2 后端与 Runtime | API 收口；LangGraph 编排；会话/预算/检查点；模型网关；LangSmith trace | FastAPI/Pydantic/OpenAPI；LangGraph + `langgraph-checkpoint-sqlite`；LangSmith；DeepSeek 仅规划/归纳 |
| L3 功能服务 | 文献/证据、RAG、数值、View Artifact、寻踪、评测 | MinerU；FTS5+bge-m3/FAISS+RRF+reranker；run store/Chronos 等；Flint；provenance；LangSmith/Ragas/sealed |
| L4 共用本地工具 | 确定性、可审计、带契约的工具 | source/evidence/provenance/run/forecast/compare/artifact；allowlist/schema/回执；不调用 LLM/不读真值 |
| L5 数据与存储 | 事实源、派生索引、原件、真值隔离 | SQLite v2（22 表，含 FTS5 虚表）+FAISS 可重建；文件系统原件；checkpoint 独立；sealed 独立 |

## 5. 请求生命周期

### 5.1 文献问答（最终）

```text
Open Notebook/CLI → POST /api/ask(question, scope, mode)
 → FastAPI 校验 → LangGraph session（thread_id=session_id）
 → plan_query：语言/意图/scope/数值约束/中英改写/子查询（规则+LLM，记录 prompt/model）
 → route=literature
 → retrieve_bm25(FTS5 top100) + retrieve_dense(bge-m3/FAISS top100)，均先 metadata filter
 → RRF(k=60) → bge-reranker-v2-m3(top40) → 去重/每篇≤3/MMR → 父块/章节扩窗/evidence_span
 → 6–8 条证据/约 4–6k tokens → evidence 摘录 或 DeepSeek claims JSON(evidence_ids)
 → 校验引用（无效丢弃/无 claim 回退/abstain）→ 持久化 sessions/claims/citations/receipts + LangSmith trace
 → 返回 answer/claims/citations/artifacts?/trace_id/langsmith_run_id
 → 用户可 trace/verify；人工复核写 human_reviews
```

### 5.2 数值/时序（最终）

```text
问题/任务(run_id/as-of/delay/窗口/模型) → LangGraph route=numeric
 → run.query（只读 as-of 可见行）→ forecast.trend / compare.conditions
 → 预测/比较结果 + 回执（输入哈希/参数/模型版本）→ View Artifact（Flint）
 → 显式 forecast.score（仅事后读取 truth_window）→ 指标/回执 → LangSmith dev / 本地 sealed 评测
```

## 6. 数据所有权与隔离

| 数据 | 位置 | 写规则 | 运行时访问 |
| --- | --- | --- | --- |
| 原始 PDF/SI/源表 | Zotero 路径（只读）/ `data/sources/` 上传副本 | 不改原件；上传按 SHA 复制；不存 BLOB | 只读 + SHA 复核 |
| 文献 metadata/筛选/标签 | `sources`（Zotero 只读 + 台账） | 缺失留空；不猜 DOI/作者 | 只读 |
| 解析/检索/向量 | `parse_versions/parse_units/chunks`、FTS5、FAISS | 版本化；索引可重建 | 经工具只读 |
| 会话/答案/引用/回执/工件 | `sessions/claims/citations/retrieval_log/receipts/output_artifacts/tool_calls/human_reviews` | 追加；引用绑定证据；回执哈希 | 读写 |
| 运行/观测 | `science_run/science_source/science_observation` | 原值不可改；缺失不补齐；单位显式 | 经数值工具只读 |
| 评测真值/人工标注 | 独立 `evals/sealed` | 仅评测维护；带版本/哈希 | **不可读** |
| LangSmith | 云端项目（毕设） | trace/experiments；不放整篇 PDF/最终真值 | 只写 trace/实验 |
| LangGraph checkpoint | `data/langgraph-checkpoints.sqlite` | 执行状态；非业务事实源 | Runtime 读写 |

**隔离规则**：运行时/检索/模型不可读 sealed；评测只读导出结果/回执 + sealed，不写运行时库；LangSmith 只做观测/开发集；测试集只评不调参。

## 7. 接口与契约

- **入口**：`POST /api/ask {question, scope, mode}` → `{session_id,status,mode,answer,claims,citations,artifacts?,retrieval,note,langsmith_run_id}`；`/api/session`、`/api/trace`、`/api/verify`、`/api/sources`、`/api/source`、`/api/upload`、`/api/artifacts`、`/api/artifacts/<id>/recompute`、`/api/review`、`/pdf/<sha>`；OpenAPI。
- **工具**：统一 envelope；schema/allowlist/预算/回执；工具确定性、无隐藏网络、不调用 LLM、不读真值。
- **证据/引用**：`evidence_span` 精确 quote/page/bbox/parse_id；claim 无有效 evidence_id 丢弃/abstain；verify 重算哈希/重抽页。
- **Artifact**：`output_artifacts` + JSON schema；`data` 来自工具；LLM 只写 Flint chart_spec/注释；provenance 包含 tool/run_ids/params/data_hash/flint_version。
- **回执/版本**：`receipts` 追加；LangSmith run id 关联；schema_version=2；解析/模型/规则版本入回执。

## 8. 质量属性

- **安全/隐私**：本地优先；Zotero 只读；原始 PDF/SI 不整篇发外部；模型可关闭；secrets/数据不入 Git。
- **可复现**：版本化 parse/模型/配置/种子；检索/重排确定性；LLM 输出记录 model/prompt/证据；评测固定样本。
- **性能**：语料 146 篇/3,035 页/13,398 块，可扩 SI/源表；BM25+FAISS 本机可跑；bge-m3/reranker CPU 需实测延迟；索引可重建。
- **健壮性**：零命中/模型失败/文件缺失/哈希不符/越界引用都有明确状态；不静默回退/不换源。
- **可测试**：对话/证据/数值/工件/评测均有契约与测试；现有 7 单测保留，新增迁移/解析/检索/Runtime/接口/工件/隔离测试。
- **可扩展**：新增功能 = 功能架构 + 工具契约 + 数据表 + 测试 + 更新图/决策；不绕过 Runtime/工具。

## 9. 文档索引

- 验收条件与风险：[../acceptance.md](../acceptance.md)。
- 最终模块实现表：[../implementation/final-module-implementation.md](../implementation/final-module-implementation.md)。
- 复用/二开总表：[../implementation/module-reuse-matrix.md](../implementation/module-reuse-matrix.md)。
- 功能架构：[functional/](functional/)（01–10）；图：[diagrams/](diagrams/)；决策：[../decisions.md](../decisions.md)。
