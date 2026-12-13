# 流程编排引擎选型建议

> 状态：建议采纳，待最终确认。
>
> 约束：不需要框架自带 UI；生产是演示环境；已有 PostgreSQL；**必须轻量、嵌入 FastAPI、不新增独立服务**；FastAPI + Vue Flow 自研画布；希望同时支持定时任务和流程编排。

## 结论

**最终建议：选择 DBOS 作为流程编排和定时执行引擎。**

理由不是“功能最多”，而是它满足新增的硬约束：

```text
Python 库
+ 现有 PostgreSQL
+ FastAPI 进程内启动
无独立控制面 / 无独立 Worker 服务
```

```text
DBOS 3.7.0
MIT License
PostgreSQL
FastAPI 进程内集成
```

不是“DBOS 功能最多”，而是它最符合当前约束：

```text
不需要额外控制面
不需要框架 UI
已有 PostgreSQL
单机演示
自有 Vue 管理界面
```

## 已验证

本地 spike 验证：

```text
durable workflow                 通过
动态步骤（按 graph 节点循环）      通过
child workflow                   通过
cron schedule                    通过
手动触发 schedule                 通过
SQLite system database           通过
PostgreSQL system database       通过
FastAPI lifespan 集成             通过
自有 API 查询 workflow/step       通过
```

验证中发现：

```text
DBOS scheduled workflow 必须接收 (scheduled_time, context)
否则触发时报参数数量错误
```

## 为什么不选其他

### Hatchet

优点：

```text
完整 UI
独立 worker
child task
成熟的工作流平台
```

但不需要 UI 时仍然要维护：

```text
PostgreSQL
migration
admin/setup
engine
worker
```

结论：

```text
保留为备选
不作为主方案
```

### Temporal

优点：

```text
最成熟的企业级 durable execution
```

但即使不用 UI，仍然需要：

```text
Temporal Server
PostgreSQL / Cassandra
Worker
生产通常还有 Elasticsearch
```

结论：

```text
当前演示项目不值得承担这个运维复杂度
```

### Inngest / Restate

两者都可自托管，也有 durable 能力，但：

```text
仍需 server 或额外运行时
生态/案例少于 DBOS/Temporal
```

结论：

```text
后续观察，不作为第一版
```

### Prefect / Airflow / Dagster

定位偏数据管道/批处理：

```text
有调度
有 DAG
但部署重、模型不贴合用户业务流程
```

### Windmill

自带画布，和现有 Vue Flow 冲突。

## 推荐架构

```text
FastAPI
  ├─ 业务 PostgreSQL
  ├─ DBOS system database
  │    ├─ workflow 状态
  │    ├─ step checkpoint
  │    └─ schedule
  ├─ 自有 Vue 管理界面
  └─ DBOS workflow
       ├─ execute_graph
       ├─ execute_node step
       └─ scheduled wrapper
```

### 数据库隔离

推荐：

```text
同一个 PostgreSQL 实例
业务库：fastapiadmin
DBOS 库：fastapiadmin_dbos
```

或者：

```text
同一个库
DBOS schema：dbos
```

不建议业务表和 DBOS 系统表混在同一 schema。

### 自有 UI 数据来源

```text
业务编排定义：task_orchestration
业务运行摘要：task_orchestration_run
底层执行状态：DBOS.list_workflows / list_workflow_steps
```

保留 `task_orchestration_run` 作为业务侧运行记录，用 DBOS workflow ID 关联。

## 动态画布适配

不要试图把任意 Vue Flow 图直接注册成 DBOS 原生 DAG。

推荐：

```python
@DBOS.workflow()
def execute_graph(graph: dict):
    for node in graph["nodes"]:
        execute_node(node)
```

约束：

```text
节点执行放在 DBOS.step
HTTP / 随机数 / 当前时间放在 step 内
条件分支基于输入或已 checkpoint 的 step 输出
并行节点通过 DBOS queue / child workflow
```

这样：

```text
画布仍是用户数据
执行仍是 durable workflow
```

## 定时任务

DBOS 支持 cron：

```python
@DBOS.workflow()
def scheduled_canvas(scheduled_time, context):
    return execute_graph(context)
```

同步现有 `task_job`：

```text
创建/修改任务
→ DBOS.apply_schedules/create_schedule
→ 任务执行
→ 回写业务运行记录
```

DBOS 默认 scheduler 轮询间隔为 30 秒，可以在配置中调整。

## 明确风险

```text
1. DBOS 没有开源工作流 UI，必须自己接运行状态
2. 多 worker 恢复需要 Conductor 或手动 recover_workflows
3. DBOS 只认 PostgreSQL，不支持 Redis/RabbitMQ 作为队列后端
4. 动态图需要自研解释器，不是原生 DAG UI
5. DBOS workflow 代码需要确定性，升级要 patching/versioning
6. 生态和社区规模小于 Temporal
```

其中第 2 条对当前单机演示不构成阻塞，但未来扩容要重新评估。

## 与 APScheduler 的关系

建议分阶段：

```text
阶段 1：APScheduler 保留
阶段 2：DBOS 接管流程画布
阶段 3：DBOS 接管长任务/重试任务
阶段 4：再评估是否迁移简单 cron
```

不要第一版就删除 APScheduler。

## 实施顺序

```text
1. 引入 dbos==3.7.0
2. DBOS system database 独立库/schema
3. FastAPI lifespan 中 DBOS.launch()
4. execute_graph + execute_node step
5. 线性画布 POC
6. 条件/并行
7. 自有 UI 查询 DBOS 状态
8. 定时任务同步
9. kill/restart 恢复验证
10. 再决定是否替换自研 runner
```

## 结论

> **DBOS 是当前约束下的首选：它不是功能最全，但它是唯一不需要为了“流程 + 定时”再养一套平台、且已有 PostgreSQL 就能落地的方案。**
