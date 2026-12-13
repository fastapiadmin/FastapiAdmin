# 定时任务 + 流程编排框架调研

> 目标：为 FastapiAdmin 选一个同时支持“定时任务”和“用户画布流程编排”的后端执行框架。
>
> 前提：当前生产是演示环境，没有真实用户；可以接受一定改造，但不能为了选型把系统变成运维负担。
>
> 调研时间：2026-12-13。结论只基于官方文档与当前仓库现状，不把厂商宣传当事实。

## 一、先明确需求

FastapiAdmin 当前有两套机制：

```text
APScheduler
  - cron / interval / date
  - 任务管理页面
  - 执行记录
  - 内置 handler

task_orchestration
  - Vue Flow 画布
  - 节点/连线 JSON
  - 自研 DAG runner
  - HTTP / 延时 / 日志 / AI Team 等 handler
```

真正想要的不是“一个能跑 cron 的库”，而是：

```text
1. 能按 cron 定时触发
2. 能执行用户保存的 DAG
3. 节点失败可重试、可超时
4. 运行状态和历史可查询
5. Python 3.12 / FastAPI 可集成
6. 自托管，不强制云服务
7. 部署复杂度可接受
8. 最好有 UI 可观测
```

其中第 2 条最关键：

> 大多数工作流引擎的 DAG 是**代码定义、启动时注册**的；  
> FastapiAdmin 的 DAG 是**用户在运行时画的**。  
> 这是选型的分水岭。

## 二、候选框架

### 1. Hatchet

官方文档：

- [DAGs as Durable Workflows](https://docs.hatchet.run/v1/directed-acyclic-graphs)
- [Cron Runs](https://docs.hatchet.run/v1/cron-runs)
- [Scheduled Runs](https://docs.hatchet.run/v1/scheduled-runs)
- [Child Spawning](https://docs.hatchet.run/v1/child-spawning)
- [Running Locally](https://docs.hatchet.run/v1/running-locally)

能力：

```text
cron / 一次性定时
DAG
durable task
child spawning
retry / timeout / concurrency
Web UI
自托管
Python SDK
```

关键限制：

```text
DAG 需要预先声明
用户画布不能直接变成一个 Hatchet DAG
需要 generic workflow + child task 或运行时解释
```

适合：

```text
应用内后台任务
AI agent / workflow
长任务
需要 UI 的运行可观测
```

### 2. Temporal

官方文档：

- [Python Schedules](https://docs.temporal.io/develop/python/workflows/schedules)
- [Temporal Schedules](https://docs.temporal.io/schedule)

能力：

```text
Schedules / cron
durable workflow
child workflow
retry / timeout / signal / query
Web UI
自托管或云
```

优点：

```text
持久化执行最成熟
长周期流程、人工审批、补偿逻辑强
```

缺点：

```text
部署组件多，运维重
代码定义 workflow，有确定性约束
对“用户动态画布”仍然需要编译器/解释器
```

适合：

```text
企业核心流程
长周期、强一致、可接受重运维
```

### 3. DBOS

官方文档：

- [Workflows](https://docs.dbos.dev/python/tutorials/workflow-tutorial)
- [Scheduling Workflows](https://docs.dbos.dev/python/tutorials/scheduled-workflows)

能力：

```text
durable Python workflow
step
cron 定时
backfill
pause / resume / delete schedule
队列 / 并发
PostgreSQL 作为系统库
```

优点：

```text
最轻：Python 库 + PostgreSQL
不需要单独的控制面
定时任务和 workflow 在同一个模型里
适合已有 PostgreSQL 的项目
```

缺点：

```text
没有 Hatchet 那种独立 workflow UI
workflow 仍然代码定义
动态用户画布的适配需要解释器
生态和案例比 Temporal/Hatchet 少
```

适合：

```text
想少部署服务
演示/中小规模
已有 PostgreSQL
不需要独立工作流 UI
```

### 4. Inngest

官方文档：

- [Cron, schedules, delayed starts](https://www.inngest.com/docs/durable-execution/guides-and-advanced/events-and-triggers/schedules-and-delayed-starts)

能力：

```text
cron
durable steps
event triggers
delayed start
fan-out
自托管/云
Python SDK
```

优点：

```text
事件驱动体验好
定时 + durable step 一体
适合 Web 应用后台任务
```

缺点：

```text
引入事件平台
动态 DAG 仍需自己解释
生态偏 TypeScript
```

### 5. Prefect

官方文档：

- [Schedules](https://www.prefect.io/docs/v3/concepts/schedules)

能力：

```text
Cron / Interval / RRule
Flow / Task
动态 Python 流程
部署 / Work Pool / Worker
UI
自托管
```

优点：

```text
Python 生态自然
动态流程能力强
定时任务完整
```

缺点：

```text
偏数据/批处理
durable 语义不如 Temporal/Hatchet
部署仍有 server + worker
```

适合：

```text
数据管道
Python 动态流程
定时报表
```

### 6. Windmill

官方文档：

- [Schedules](https://www.windmill.dev/docs/core_concepts/scheduling)
- [Flows](https://www.windmill.dev/docs/getting_started/flows_quickstart)

能力：

```text
脚本 + Flow
cron 定时
Web UI 画布
Python / TypeScript / Go / SQL
自托管
运行历史
错误处理
```

优点：

```text
最接近“现成画布 + 定时 + UI”
Python 脚本可直接用
```

缺点：

```text
是另一套平台，不是 FastAPI 内部库
会替代现有 Vue Flow 画布
权限、用户、组织模型需要重新对接
```

适合：

```text
愿意把编排整体交给 Windmill
不想自己维护画布和执行器
```

### 7. Airflow

官方文档：

- [Authoring and Scheduling](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/index.html)

能力：

```text
DAG
cron / timetable
retry
UI
自托管
```

问题：

```text
面向数据/批处理
DAG 代码定义
调度器、Web Server、Metadata DB、Executor 组件多
不适合低延迟 Web 业务编排
```

适合：

```text
ETL
数据仓库
离线批处理
```

### 8. Dagster

官方文档：

- [Schedules](https://docs.dagster.io/guides/automate/schedules)

能力：

```text
Asset / Job
Schedule / Sensor
UI
自托管
```

适合：

```text
数据资产
数据质量
数据管道
```

不适合：

```text
用户动态业务流程画布
```

### 9. Kestra

官方文档：

- [Schedule Trigger](https://kestra.io/docs/workflow-components/triggers/schedule-trigger)

能力：

```text
YAML workflow
Schedule trigger
Web UI
自托管
```

适合：

```text
运维自动化
数据/基础设施编排
```

问题：

```text
YAML 为中心
Python 集成不如 Hatchet/DBOS
```

### 10. Argo Workflows

官方文档：

- [Cron Workflows](https://argo-workflows.readthedocs.io/en/latest/cron-workflows/)

能力：

```text
Kubernetes 容器 DAG
CronWorkflow
UI
```

问题：

```text
必须上 Kubernetes
每个节点是容器
对 FastAPI 内部 handler 不友好
```

适合：

```text
K8s 批处理
CI/CD
容器化任务
```

### 11. APScheduler / Celery 基线

`APScheduler`：

```text
轻量
cron 简单
但进程内调度
多 worker 需要自己做锁
没有分布式执行/重试/子流程
```

`Celery + Beat`：

```text
有定时和任务队列
但 Canvas 不是 durable workflow engine
重试/超时/可观测需要自己补
```

## 三、横向对比

| 方案 | 定时 | 流程编排 | 动态用户画布 | Python | 自托管难度 | 独立 UI | 定位 |
|---|---|---|---|---|---|---|---|
| Hatchet | ✅ | ✅ DAG/durable | ⚠️ 需 child task/解释器 | ✅ | 中 | ✅ | 应用工作流 |
| Temporal | ✅ | ✅ durable | ⚠️ 需编译/解释 | ✅ | 高 | ✅ | 企业级 |
| DBOS | ✅ | ✅ durable | ⚠️ 需解释器 | ✅ | 低 | ⚠️ | 轻量 durable |
| Inngest | ✅ | ✅ durable step | ⚠️ 需解释器 | ✅ | 中 | ✅ | 事件驱动 |
| Prefect | ✅ | ✅ Flow | ✅ 动态 Python | ✅ | 中 | ✅ | 数据/流程 |
| Windmill | ✅ | ✅ Flow | ✅ 自带画布 | ✅ | 中 | ✅ | 低代码平台 |
| Airflow | ✅ | ✅ DAG | ❌ 代码 DAG | ✅ | 高 | ✅ | 数据批处理 |
| Dagster | ✅ | ✅ Asset/Job | ❌ | ✅ | 高 | ✅ | 数据资产 |
| Kestra | ✅ | ✅ YAML | ⚠️ | ⚠️ | 中 | ✅ | 运维编排 |
| Argo | ✅ | ✅ 容器 DAG | ❌ | ⚠️ | 高 | ✅ | K8s 批处理 |

说明：

```text
“动态用户画布”不是指框架能不能画图，
而是指用户保存的任意 nodes/edges 能否在运行时直接执行。
```

## 四、初版判断（把 UI 视为加分项时）

> 以下是初版结论。由于后来明确“不需要框架 UI”，最终结论见第五节。

### 初版推荐一：Hatchet，作为主 POC

理由：

```text
定时 + DAG + durable + UI 都有
自托管比 Temporal 轻
Python SDK 完整
child spawning 可以承接动态流程
当前已有 POC 代码
```

风险：

```text
需要额外控制面、数据库、worker
DAG 代码定义，用户画布需要适配层
```

### 初版推荐二：DBOS，作为轻量备选

如果目标是：

```text
不想再部署一套控制面
已经有 PostgreSQL
只要能定时 + durable workflow
不需要独立工作流 UI
```

DBOS 比 Hatchet 更轻：

```text
Python 库
+ 现有 PostgreSQL
+ 应用内 worker
```

它非常适合“演示环境/小规模”。

### 初版推荐三：Windmill，作为现成平台方案

如果目标是：

```text
不想维护 Vue Flow + runner
直接要现成画布、cron、运行历史、UI
```

Windmill 最省开发，但会把编排平台整体迁过去。

### 不推荐作为主方案

```text
Airflow / Dagster
  数据批处理定位，太重

Argo
  必须 Kubernetes

Kestra
  YAML 为中心，和现有 Vue Flow 不匹配
```

## 五、无 UI 约束下的结论

如果 FastapiAdmin 使用自己的 Vue 管理界面，不需要框架自带 UI，那么选型标准会明显变化：

```text
不需要 Hatchet Dashboard
不需要 Temporal Web UI
不需要 Prefect UI
不需要 Windmill 自带画布
```

这时 Hatchet 的独立 UI 不再是优势，反而意味着：

```text
多一套 API Server + Engine + Web
多一个工作流数据库
多一个 worker 连接面
```

对比无 UI 部署成本：

| 方案 | 额外服务 | 是否需要框架 UI | 适合 |
|---|---|---|---|
| DBOS | 无控制面，复用 PostgreSQL | 不需要 | 演示、轻量、自建后台 |
| Hatchet | Engine/API + Web + DB + Worker | 可选但组件仍在 | 需要完整工作流平台 |
| Temporal | Server + DB + Worker | 可选但组件仍在 | 企业级 |
| Prefect | Server + Worker | 可选但组件仍在 | 数据流程 |
| Windmill | 完整平台 | 画布是核心 | 放弃自研画布 |

### 结论

**没有框架 UI 需求时，DBOS 比 Hatchet 更适合 FastapiAdmin 的演示环境。**

原因：

```text
1. DBOS 是 Python 库，不是独立平台
2. 直接复用现有 PostgreSQL
3. 支持 cron 定时
4. 支持 durable workflow / step
5. 支持队列、并发、重试基础能力
6. 运行记录可通过 DBOS API 读取，再映射到自己的页面
7. 不需要额外维护 Hatchet 控制面
```

代价：

```text
1. 没有现成工作流 UI，需要自己接运行数据
2. workflow 仍然是代码定义
3. 用户动态画布需要解释器/child workflow
4. 生态和案例少于 Temporal/Hatchet
```

## 六、深度验证结果

### DBOS 本地 spike

版本：

```text
dbos 3.7.0
License: MIT
Python >= 3.10
```

验证环境：

```text
第一次：SQLite system database
第二次：真实 PostgreSQL system database（临时库）
```

验证内容：

```text
1. durable workflow
2. 动态步骤（按 graph 节点循环调用 step）
3. child workflow
4. cron schedule 创建
5. 手动触发 schedule
6. PostgreSQL system database
7. workflow 状态查询
```

结果：

```text
动态步骤：通过
child workflow：通过
schedule 创建/触发：通过
PostgreSQL：通过
workflow 状态：SUCCESS
```

实测发现的关键细节：

```text
DBOS 的 scheduled workflow 函数签名必须是：
(scheduled_time, context)

不能直接用一个单参数函数注册 schedule，
否则触发时报 “takes 1 positional argument but 2 were given”。
```

这不是文档摘要能看出来的，必须实际跑一遍。

### DBOS FastAPI 集成 spike

额外验证：

```text
FastAPI lifespan 中 DBOS.launch()
POST /runs 启动 workflow
GET /runs 查询 workflow 状态
GET /runs/{id} 取结果
```

结果：

```text
POST /runs -> 200，返回 workflow_id
GET /runs -> 200，状态 PENDING
GET /runs/{id} -> 200，拿到 step 结果
```

说明：

```text
DBOS 可以直接嵌进 FastAPI 进程
自有 API 可以查询 workflow 状态和结果
不需要 Hatchet 那样的独立控制面
```

### DBOS 的真实架构

官方文档写得很明确：

```text
DBOS = Python library + Postgres
没有独立编排服务器
```

单机：

```text
应用启动时扫描 PENDING workflow
自动从最后一个完成 step 恢复
```

多机：

```text
需要 DBOS Conductor
或手动调用 DBOS.recover_workflows()
```

这意味着：

```text
单机演示：DBOS 运维最低
多机高可用：DBOS 需要额外协调，不是完全零运维
```

### DBOS 适合用户画布的原因

可以用一个稳定的 generic workflow：

```python
@DBOS.workflow()
def execute_graph(graph: dict):
    for node in graph["nodes"]:
        execute_node(node)
    return ...
```

`graph` 是 workflow 输入快照，循环顺序由输入决定，恢复时输入不变，因此满足确定性要求。

但要注意：

```text
节点执行必须放在 step 里
外部 HTTP / 随机数 / 当前时间不能直接写在 workflow 函数里
条件分支必须基于输入或已 checkpoint 的 step 输出
```

### DBOS 的代价

```text
没有开源工作流 UI（Conductor 是可选控制面）
system database 需要单独 database 或 schema
多机恢复要自己做
workflow 代码升级需要 patching/versioning
生态比 Temporal/Hatchet 小
动态画布仍需自己的解释器
```

### Hatchet 的无 UI 成本

即使不用 Dashboard，Hatchet Compose 仍然包含：

```text
PostgreSQL
migration
admin/setup
engine
worker
```

Hatchet Lite 把 UI、API、Engine 打包成一个容器，但控制面仍然存在。

所以“不要 UI”不会让 Hatchet 变成 DBOS 那样的库。

### Temporal 的无 UI 成本

Temporal 即使不用 Web UI，仍然需要：

```text
Temporal Server
PostgreSQL / Cassandra
（生产通常还需要 Elasticsearch）
Worker
```

它不会因为去掉 UI 而变成轻量库。

### Inngest / Restate 的位置

Inngest：

```text
支持自托管
支持 --no-ui
但仍然是 server + event API + runner + queue + executor
```

Restate：

```text
单二进制 + durable execution
也支持 cron/定时
但生态和案例比 DBOS/Temporal 少
```

这两者可以作为后续对照，但当前不作为第一优先。

## 七、当前排序（暂定，不是最终结论）

基于目前证据：

```text
第一候选：DBOS
第二候选：Hatchet
企业级备选：Temporal
后续观察：Restate / Inngest
```

原因：

```text
不需要 UI
已有 PostgreSQL
演示环境
单机为主
希望定时 + 流程统一
```

DBOS 目前最贴合这组约束。

但还不能直接定案，因为以下问题尚未验证：

```text
1. DBOS 在 FastAPI 现有 lifespan 中的启动/关闭行为
2. 与业务 PostgreSQL 连接池/事务的隔离
3. 自研页面读取 DBOS workflow/step 的分页和性能
4. 多 worker 部署时的恢复策略
5. 动态图的并行分支/条件分支语义
6. 与现有 handler registry 的适配成本
7. DBOS 升级时 system schema 的兼容性
```

## 八、下一轮验证清单

不要先写业务代码，先做四个最小实验：

```text
实验 A：FastAPI + DBOS lifespan
实验 B：一个画布 + 条件/并行节点
实验 C：自研 UI 查询 DBOS workflow/step
实验 D：kill worker 后恢复
```

每个实验记录：

```text
启动耗时
代码量
失败恢复行为
数据库写入量
页面查询延迟
```

只有四项都通过，才值得把 Hatchet POC 降级或删除。

## 九、结论状态

当前不是“最终选 DBOS”，而是：

> **在没有框架 UI、已有 PostgreSQL、单机演示的约束下，DBOS 是目前证据最强的候选；但还需要 FastAPI/恢复/并行/自研 UI 四项验证。**

Hatchet 仍保留为备选，Temporal 作为企业级兜底。

## 十、GitHub 实时数据（2026-12-13 采样）

数据来源：GitHub REST API，读取 `stargazers_count`、`pushed_at`、`releases/latest`、`open_issues_count`、`stats/participation`。

| 项目 | Stars | Forks | 最近 push | 最新 Release | Open Issues | 近 4 周提交 | License |
|---|---:|---:|---|---|---:|---:|---|
| apache/airflow | 47,916 | 18,580 | 2026-12-13 | 3.4.0 / 2026-11-06 | 2,231 | — | Apache-2.0 |
| kestra-io/kestra | 30,498 | 3,577 | 2026-12-12 | v2.1.0 / 2026-12-01 | 682 | — | Apache-2.0 |
| celery/celery | 29,363 | 5,320 | 2026-12-13 | v5.7.0 / 2026-11-05 | 791 | — | NOASSERTION |
| temporalio/temporal | 25,042 | 2,215 | 2026-12-13 | v1.32.3 / 2026-12-07 | 1,076 | 265 | MIT |
| PrefectHQ/prefect | 24,324 | 2,733 | 2026-12-13 | 3.9.8 / 2026-12-10 | 827 | — | Apache-2.0 |
| windmill-labs/windmill | 19,083 | 1,197 | 2026-12-13 | v1.908.1 / 2026-12-12 | 851 | — | NOASSERTION |
| argoproj/argo-workflows | 17,155 | 3,766 | 2026-12-13 | v4.1.7 / 2026-11-25 | 1,414 | — | Apache-2.0 |
| dagster-io/dagster | 16,543 | 2,477 | 2026-12-12 | 1.13.33 / 2026-12-10 | 2,631 | — | Apache-2.0 |
| hatchet-dev/hatchet | 8,448 | 561 | 2026-12-12 | v0.123.4 / 2026-12-07 | 111 | 184 | MIT |
| agronholm/apscheduler | 7,764 | 861 | 2026-11-21 | 3.11.3 / 2026-06-28 | 131 | 1 | MIT |
| inngest/inngest | 6,125 | 415 | 2026-12-13 | v1.53.0 / 2026-11-12 | 282 | 81 | NOASSERTION |
| restatedev/restate | 4,818 | 264 | 2026-12-11 | v1.8.1 / 2026-10-21 | 516 | 326 | NOASSERTION |
| dbos-inc/dbos-transact-py | 1,741 | 140 | 2026-12-11 | 3.7.0 / 2026-11-24 | 13 | 27 | MIT |

### 怎么解读

```text
Stars 代表关注度，不代表适合度。
Open Issues 代表维护压力/社区规模，不等于代码质量。
近 4 周提交量更能反映当前维护活跃度。
```

几个明显信号：

```text
APScheduler：
  7.7k stars，但最新 release 是 2026-06，
  近 4 周仅 1 次提交 → 维护节奏偏慢。

DBOS Python：
  1.7k stars，规模小，
  但近 4 周 27 次提交、13 个 open issues、MIT，
  属于“小但活跃”。

Hatchet：
  8.4k stars，近 4 周 184 次提交，
  MIT，维护活跃。

Temporal：
  25k stars，近 4 周 265 次提交，
  MIT，成熟但工程重量高。

Restate：
  4.8k stars，近 4 周 326 次提交，
  活跃，但生态仍需观察。

Airflow / Dagster / Prefect / Kestra / Windmill：
  stars 高，但定位是数据/平台，
  不是“嵌入 FastAPI 的轻量执行库”。
```

### 对选型的影响

DBOS 的 star 数明显少于 Hatchet/Temporal，这是事实，也是风险：

```text
社区小
第三方资料少
遇到冷门问题可参考的案例少
```

但 DBOS 的维护活跃度和 MIT 许可正常，且它的架构最贴合当前项目。

这不是“选 star 最多的”，而是：

```text
选维护活跃、许可清晰、架构匹配、可验证的方案
```

最终建议仍然是：

```text
DBOS：第一候选
Hatchet：备选
Temporal：企业级兜底
```

## 十一、补充候选（最后一轮）

### Resonate

定位：轻量 durable execution，Python SDK 支持本地模式和服务端模式。

官方文档：

- [Python SDK](https://docs.resonatehq.io/develop/python)
- [Schedules & cron](https://docs.resonatehq.io/reference/schedules)
- [Deploy](https://docs.resonatehq.io/deploy)

能力：

```text
durable function / promise
本地模式：无 server
远程模式：Resonate Server + PostgreSQL
内置 cron schedule
worker 故障自动重派
```

优点：

```text
比 DBOS 更轻的本地开发体验
Python 3.12
cron 是内置能力
PostgreSQL 生产存储
Apache-2.0
```

关键风险：

```text
主仓库 stars 约 713
Python SDK 仓库 stars 约 35
Python SDK 最近 push 2026-09-14
cron 仅 UTC
day-of-week 使用 Quartz 编号（1=Sunday）
server 单实例，无内建多 server 协调
生态和案例很少
```

判断：

```text
概念很合适，但成熟度不足。
不建议作为生产主方案；
如果要做“轻量 durable”对照 POC，可以观察。
```

### Restate

定位：durable execution + 单二进制 server + SDK。

官方文档：

- [Cron Jobs](https://docs.restate.dev/guides/cron)
- [Python timers](https://docs.restate.dev/develop/python/durable-timers)

能力：

```text
durable execution
durable timers
virtual objects
single binary server
Python SDK
```

关键限制：

官方明确写着：

```text
Restate doesn't have built-in cron functionality
```

cron 需要自己用 durable timer + 自建调度服务实现。

判断：

```text
durable 能力强，活跃度高（约 4.8k stars）
但不能直接替代 APScheduler
需要自己维护 cron 调度器
```

### Dapr Workflow

定位：Dapr 的 durable workflow building block。

官方文档：

- [Workflow overview](https://docs.dapr.io/developing-applications/building-blocks/workflow/workflow-overview/)
- [Jobs overview](https://docs.dapr.io/developing-applications/building-blocks/jobs/jobs-overview/)

能力：

```text
durable workflow
child workflow
Python SDK
HTTP/gRPC 管理 API
Jobs API 支持定时
```

问题：

```text
需要 Dapr sidecar
需要 Scheduler 服务
需要 state store
Workflow 和 Jobs 是两个 building block
运维面比 DBOS/Prefect 更大
```

判断：

```text
如果已经在用 Dapr，值得考虑
单独为 FastapiAdmin 引入 Dapr，不划算
```

### Trigger.dev

定位：TypeScript 优先的 background jobs / workflows 平台。

GitHub：

- 16,949 stars
- 活跃
- Apache-2.0（GitHub API 显示）

问题：

```text
Python 不是第一等公民
更适合 TS/Node 项目
```

判断：

```text
不适合 FastAPI + Python handler 为主的系统
```

### Flyte

定位：Python 数据/ML workflow，Kubernetes 原生。

问题：

```text
需要 Kubernetes
偏数据/ML 管道
不是应用内轻量流程引擎
```

判断：

```text
不适合当前场景
```

## 十二、补充候选结论

| 方案 | 定时 | 流程 | 额外服务 | 成熟度 | 结论 |
|---|---|---|---|---|---|
| Resonate | ✅ 内置 cron | ✅ durable | 可选 server + PG | 低 | 观察，不主选 |
| Restate | ❌ 无内置 cron | ✅ durable | 单二进制 server | 中高 | 不适合直接替代 APScheduler |
| Dapr Workflow | ✅ Jobs API | ✅ durable | sidecar + scheduler + state store | 高 | 已有 Dapr 才考虑 |
| Trigger.dev | ✅ | ✅ | 平台 | 高 | TS 优先，不适合 |
| Flyte | ✅ | ✅ | K8s | 高 | 数据/ML，不适合 |

最终：

```text
没有出现一个“明显优于 Prefect/DBOS”的新方案。
Prefect 仍然是“流程编排体验 + 生态”最好的选择。
DBOS 仍然是“无 UI + 最少组件 + durable”最好的选择。
Resonate 是概念最接近 DBOS 的小型替代，但成熟度不足。
Restate 的 cron 缺失使其不能直接替代 APScheduler。
Dapr 的 sidecar/scheduler/state store 对当前项目过重。
```
