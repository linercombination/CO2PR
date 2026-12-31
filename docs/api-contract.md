# HTTP v1 · 研究工作台

[OpenAPI 3.1](openapi.json) 由 [Pydantic 模型](contracts.py) 生成。下表给出每个入口的调用案例。[合成响应集](api-responses.json)按路径列出全部 JSON 成功响应，PDF 按字节流返回。模型负责形状，服务另核对资源权限、版本、指标白名单与跨对象关系。本文描述目标契约。

## 访问与错误

基址 http://127.0.0.1:8765。除健康摘要外全部请求含 Authorization: Bearer `<token>`。仅允许本机受控来源，校验 Host 和 Origin，拒绝跨域读取。PDF 由前端鉴权取流。列表响应 items、next_cursor，limit 默认 20，最大 100，游标绑定身份、排序、范围和快照。所有 POST 必带 Idempotency-Key，复核须与 request_id 相等。按主体、路径和键查重，同体复用，异体或过期版本返回 409。不得自报 actor。

|HTTP|状态或错误码|处理|
|---|---|---|
|200|succeeded|无匹配为 insufficient_evidence，历史不足为 insufficient_data，不自动重试|
|202|queued 或 waiting_review|按会话或作业 ID 查询，未形成答案时 answer_status 为 null|
|401 / 403 / 404|unauthorized / not_allowed / not_found|重新授权或修正对象，不暴露路径|
|409 / 422|conflict / invalid_request|刷新版本或改正参数|
|413 / 415 / 416|too_large / unsupported_media / invalid_range|修正上传或 Range|
|429 / 504|budget_exceeded / timeout|终止任务，只有瞬态只读超时可在剩余预算内重试|
|500 / 503|internal_error / unavailable|执行失败，缺索引不能报零命中。未审计写入先对账|

错误体示例 `{"code":"conflict","message":"目标已变更","retryable":false,"request_id":"k1"}`。降级在 warnings 和回执记录请求模型、实际模型、原因与权限。evidence 默认本地。auto 仅在显式 allow_external、来源许可、环境许可、预算与模型可用且需归纳时调用 DeepSeek。llm 同样受限，拒绝外发、模型失败或输出无效均回退摘录。所有数值动作须显式 numeric，忽略生成模式，评分另验权限。

## 端点与调用案例

|方法与路径|示例请求（省略公共头）|结果|授权与审计|
|---|---|---|---|
|GET /api/health|GET /api/health|200 仅 status|匿名 · 健康摘要，无业务写入|
|GET /api/sources|GET /api/sources?q=MEA&role=si&limit=10|许可来源列表|读者 · 来源投影，访问日志|
|GET /api/source/{source_id}|GET /api/source/s1|id、version、fields 含关联、解析、可检索原因及下一步|读者 · 关联及元数据，访问日志|
|GET /api/runs|GET /api/runs?limit=5|可审阅运行列表，预测主体不可读全表|审阅员 · 运行清单，访问日志|
|GET /api/runs/{run_id}|GET /api/runs/r1|fields 含 series 与实验映射|审阅员 · 运行映射，访问日志|
|GET /api/runs/{run_id}/series/{series_id}/observations|GET /api/runs/r1/series/fe1/observations?as_of_s=1200&delay_s=0|仅可见点，两个时间参数必填|分析员 · run.query，切片访问日志|
|POST /api/ask|POST /api/ask 使用下方 literature 或 numeric 请求|200 结果或 202 待办，返回 session_id|研究者或分析员 · 问答图，写会话和工具回执；score 另验评分权|
|GET /api/sessions|GET /api/sessions?limit=10|本人历史列表|读者 · 本人历史，访问日志|
|GET /api/session/{session_id}|GET /api/session/q1?export=json|会话快照、状态、引用、限制及回执|读者 · 会话投影，导出记访问|
|GET /api/trace/{session_id}|GET /api/trace/q1|锚点、快照、回执和已生成报告，存储地址匿名化|核验读者 · 出处投影，访问日志|
|POST /api/verify|POST /api/verify 使用下方 q1|五维判定、理由、人工状态和回执|核验员 · provenance.verify，写报告和回执|
|GET /pdf/{sha256}|GET /pdf/304100cd4db5f85f0804e00866a37143a7ca214d5b4c09d99fef829cb8b0a344?association_id=sa_6b360669bf99e1b86aa70bf1239efac5284571d2f2deac181eb0ef3ada80f1b4，Range: bytes=0-511|独立格式示例，授权且关联匹配才返回 206，整件 200|读者 · 授权原件流，记录关联与 Range|
|POST /api/uploads|POST /api/uploads 使用下方字段，file 换成二进制 multipart|202 返回 job_id、关联与状态|上传者 · 暂存与登记，写作业及回执|
|GET /api/jobs/{job_id}|GET /api/jobs/j1|state、searchable、reason、next_action|上传者或管理员 · 作业投影，访问日志|
|GET /api/artifacts|GET /api/artifacts?session_id=q2|会话工件列表|读者 · 工件清单，访问日志|
|GET /api/artifacts/{artifact_id}|GET /api/artifacts/art1?revision=1&export=json&data_hash=ad6cc78c91e98c4862ebafb5b3c03625f0f46069e5695682905917f5bb61d8e7|锁定版本导出，省略 export 时可浏览最新|读者 · 工件投影，导出记修订|
|POST /api/artifacts/{artifact_id}/recompute|POST /api/artifacts/art1/recompute 使用下方 params|201 返回新版本与摘要，旧版保留|分析员 · 重算用例，追加修订和回执|
|POST /api/review|POST /api/review 使用下方 k1|201 决定、审核人和回执，未决任务条件更新|人工操作员 · 复核用例，写意见和回执|

工件导出要求 revision 和 data_hash，export=json 返回含 provenance 的 JSON，PNG、SVG 和 CSV 由工作台从同一导出快照生成。target_type=artifact 时 expected_version 就是 revision，另须 data_hash。review 的 task_id、interrupt_id 和 state_version 从 pending 获取。核验与复核分权。operation=resolve 须携带上述待办字段；operation=annotate 只附目标、版本、request_id、意见和理由，禁止传待办字段或触发恢复。

## 合成请求与结果

下列对象按键独立取用，路径键对应 POST 请求体。literature、describe、compare、score 均发送至 /api/ask。result 是预测输出长表。文献案例按两篇均需报告 200 mA/cm² 与超过 100 h 处理。q1 只能摘录 s1 的 10 h，s2 未发布，不能给肯定结论。人工示例假设之后另有 c1 的待办，上传与比较独立演示。空 source_ids 表示空集，省略才取全部获准来源，空过滤维度不限制。响应 effective_scope 必须列 snapshot_id、association_ids、source_ids 和 excluded。文献 retrieval 含候选数、实际窗口、覆盖和缺口，纯数值可为空对象。claim 的 citation_ids 只能引用本次 citations。

```json
{
  "literature": {
    "question": "请列出两篇各自的电流密度和时长，是否在 200 mA/cm² 下超过 100 h？",
    "source_ids": [
      "s1",
      "s2"
    ],
    "filters": {
      "roles": [
        "main",
        "si"
      ]
    }
  },
  "/api/ask": {
    "question": "预测下一点",
    "numeric": {
      "series": [
        {
          "run_id": "r1",
          "series_id": "fe1"
        }
      ],
      "as_of_s": 1200,
      "delay_s": 0,
      "task_version": "point-v1",
      "action": "forecast",
      "horizon_s": 600,
      "model": "persistence"
    }
  },
  "result": [
    {
      "kind": "observed",
      "signal": "FE_CO",
      "time_s": 0,
      "unit": "fraction",
      "value": "0.210"
    },
    {
      "kind": "observed",
      "signal": "FE_CO",
      "time_s": 600,
      "unit": "fraction",
      "value": "0.200"
    },
    {
      "kind": "observed",
      "signal": "FE_CO",
      "time_s": 1200,
      "unit": "fraction",
      "value": "0.190"
    },
    {
      "kind": "forecast",
      "signal": "FE_CO",
      "time_s": 1800,
      "unit": "fraction",
      "value": "0.190"
    }
  ],
  "score": {
    "question": "评估预测",
    "numeric": {
      "action": "score",
      "artifact_id": "art1",
      "revision": 1,
      "data_hash": "ad6cc78c91e98c4862ebafb5b3c03625f0f46069e5695682905917f5bb61d8e7",
      "protocol_id": "point-v1",
      "metrics": [
        "MAE",
        "RMSE"
      ]
    }
  },
  "compare": {
    "question": "并列两个运行",
    "numeric": {
      "series": [
        {
          "run_id": "r1",
          "series_id": "fe1"
        },
        {
          "run_id": "r2",
          "series_id": "fe2"
        }
      ],
      "as_of_s": 1200,
      "delay_s": 0,
      "task_version": "compare-v1",
      "action": "compare",
      "window_s": {
        "start": 0,
        "end": 1200
      },
      "condition_fields": [
        "membrane"
      ]
    }
  },
  "describe": {
    "question": "计算保持率",
    "numeric": {
      "series": [
        {
          "run_id": "r1",
          "series_id": "fe1"
        }
      ],
      "as_of_s": 3600,
      "delay_s": 0,
      "task_version": "retention-v1",
      "action": "describe"
    }
  },
  "/api/verify": {
    "target_type": "session",
    "target_ref": "q1",
    "expected_version": 1
  },
  "/api/review": {
    "target_type": "claim",
    "target_ref": "c1",
    "expected_version": 1,
    "request_id": "k1",
    "task_id": "t1",
    "interrupt_id": "i1",
    "state_version": 2,
    "verdict": "human_verified",
    "reason": "已对照原页及条件段",
    "operation": "resolve"
  },
  "/api/uploads": {
    "file": "fixture.pdf",
    "role": "si",
    "source_id": "s1"
  },
  "/api/artifacts/{artifact_id}/recompute": {
    "expected_revision": 1,
    "data_hash": "ad6cc78c91e98c4862ebafb5b3c03625f0f46069e5695682905917f5bb61d8e7",
    "params": {
      "series": [
        {
          "run_id": "r1",
          "series_id": "fe1"
        }
      ],
      "as_of_s": 1200,
      "delay_s": 0,
      "task_version": "point-v1",
      "action": "forecast",
      "horizon_s": 1200,
      "model": "persistence"
    }
  }
}
```

合成响应集的 forecast_session、score_session、score_table 分别给出两个问答响应及评分工件。评分示例的输入摘要覆盖 [冻结工件引用,目标实测值]。point-v1 仅接受 600 秒网格上的截点与正时域。window-v1 还要求时域不少于 1800 秒。describe 使用 retention-v1，compare 使用 compare-v1。

串行数值案例先使用 /api/ask 键下请求创建 q2 和 art1 第 1 版。实际末点 1200 s，持平预测 1800 s 为 0.190。显式 score 才读取假设实测 0.180，单点 MAE 和 RMSE 均为 0.010，即 1 个百分点。重算改时域后目标为 2400 s，产生第 2 版，不重写评分。所有示例值仅供契约测试。

管理 CLI 示例 `co2pr runs ingest --manifest example.json`，管理员提交本地授权映射清单，按文件、表、列和版本幂等写入，逐列报告拒绝原因和回执。问答 CLI 与 HTTP 共享用例，管理权限独立。

## 会话读取和降级判定

requested_mode 记录解析数值动作后的请求模式，mode 为实际执行模式。requested_model 和 effective_model 分列请求与实际模型，不适用为 null。external_calls 记录外部调用次数，degradation 列出原因。仅稠密不可用时沿用同一快照的 BM25 并注明 dense_unavailable。两路均不可用返回 503。模型超时且有证据时回退摘录并记 model_timeout，父任务整体超时返回 504。无匹配与历史不足仍是 200 业务结果。

会话读取与 export=json 使用同一授权投影。reports 列出核验范围和五维结果，review_history 按目标版本保留人工记录。interpretation_verified 仅表示解释本身已获无争议的人工确认。provenance 列出快照及回执集合，content_hash 对补全模型默认字段后除 provenance 以外的会话正文按 M08 取摘要。实际语义校验需重新定位原件及比对支持关系，示例检查只验证结构与交叉引用。

管理导入 CLI 仅管理员可用，运行 run.ingest，读取授权清单、写运行及序列并输出逐列映射和导入回执。
