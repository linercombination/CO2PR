# CO2PR Notebook

研究者可以追问一条 CO₂ 电还原稳定性结论来自哪篇文献、哪次运行，以及预测当时能看到哪些观测。文献问答按实验核对条件，数值分析以固定时点的历史数据为输入。本文档定义目标系统，接口示例和合成数据不代表真实实验结果。

![架构](docs/architecture/diagrams/overall.png)

交付顺序为文献证据问答优先，时序预测和 View Artifact 随后。阶段门、签字与进度仅见[阶段验收](docs/phased-acceptance.md)。

## 按任务阅读

- 研究设计见[任务边界](docs/roadmap.md)、[来源与盘点](docs/sources.md)和[时序任务书](docs/architecture/functional/05-numeric-analysis.md)。
- 系统设计见[架构索引](docs/architecture/README.md)、[模块实现](docs/implementation/final-module-implementation.md)、[依赖复用](docs/implementation/module-reuse-matrix.md)与[决策](docs/decisions.md)。
- 集成与验证见[HTTP 示例](docs/api-contract.md)、[迁移](docs/implementation/migrations.md)、[验收](docs/acceptance.md)和[评审复验矩阵](docs/review-matrix.md)。

## 三种复现方式

### 合成自测

Windows PowerShell，Python 3.11 以上。以下命令不需要本地论文、密钥或封存数据。Pydantic 仅用于设计契约，OpenAPI 可用 `python docs/contracts.py` 重新生成。

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -e . "pydantic==2.14.4"
.\.venv\Scripts\python -m unittest discover -s tests -v
.\.venv\Scripts\python docs/check_contracts.py
```

终端输出单测与文档校验结果。缺依赖时核对解释器与锁定版本。MinerU 使用独立 Python 3.12 环境，前端单独锁定 Node、pnpm 和依赖，验收保存锁文件、权重摘要和硬件信息。

### 授权本地复现

按[本地数据说明](data/README.md)准备已授权数据库和对应原件。先运行 `python -m co2pr_nb status` 核对范围，再运行 `python -m co2pr_nb ask "What stability duration was reported?" --mode evidence --json`。用返回的会话号替换 SESSION，分别执行 `python -m co2pr_nb trace --session SESSION --json` 和 `python -m co2pr_nb verify --session SESSION --json`。输出为本地会话与核验结果。原件丢失应报告断链，禁止补造定位。

### 独立封存评测

见证人按[封闭协议](docs/architecture/functional/07-evaluation.md)核对冻结候选、留出清单和权限。缺 manifest、哈希不符或隔离失败则停止。仅一次正式运行，输出到本地 evals/runs，开发者只接收允许披露的汇总。
