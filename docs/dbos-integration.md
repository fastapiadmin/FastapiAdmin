# DBOS 接入说明

## 目标

```text
FastAPI 进程内运行 DBOS
不新增独立服务
复用现有 PostgreSQL
同时支持定时任务和画布 workflow
```

## 1. 创建 DBOS 系统库

推荐独立 database：

```sql
CREATE DATABASE fastapiadmin_dbos OWNER fastapiadmin;
```

如果使用已存在的 PG 数据卷，`docker/postgres/init/02-create-dbos-db.sql` 不会自动执行，需要手动创建。

## 2. 配置

`docker/.env`：

```dotenv
DBOS_SYSTEM_DATABASE_URL=postgresql://fastapiadmin:<password>@postgres-vector:5432/fastapiadmin_dbos
DBOS_APPLICATION_NAME=fastapiadmin
DBOS_SYSTEM_SCHEMA=dbos
```

生产必须显式配置 system database；开发/测试环境未配置时使用本地 SQLite。

## 3. 启动行为

FastAPI lifespan 中：

```text
DBOS(config=...)
→ 导入并注册 dbos_workflows
→ DBOS.launch()
```

开发/测试环境未配置 system database 时：

```text
DBOS 使用本地 SQLite system database
```

生产环境缺少配置时启动失败，不会静默使用 SQLite。

## 4. 当前 workflow

```text
app/modules/task/orchestration/dbos_workflows.py
```

包含：

```text
execute_canvas
scheduled_canvas
start_canvas_run
wait_canvas_run
create_canvas_schedule
```

`execute_canvas` 已经是 per-node step 执行；条件节点在 workflow 内判断，
handler 在 DBOS step 中重试/超时。

## 5. 定时任务签名

DBOS 的 scheduled workflow 必须是：

```python
async def scheduled_canvas(scheduled_time, context):
```

不能写成单参数函数。

## 6. 观察

```text
DBOS.list_workflows()
DBOS.list_workflow_steps()
DBOS.list_schedules()
```

自有 Vue 页面后续通过 FastAPI 接口读取这些状态。

## 7. 当前运行路径

`/task/orchestration/run/{id}` 现在只走 DBOS：

```text
POST /task/orchestration/run/{id}
→ DBOS execute_canvas
→ 每个 handler 一个 DBOS step
→ 等待 DBOS workflow 结果
→ 回写 task_orchestration_run
→ dbos_workflow_id 持久化到运行记录
```

编排执行只走 DBOS，不再回退到旧 runner。

## 8. 触发器支持范围

DBOS schedule 原生只支持 cron，因此 DBOS 模式下：

```text
cron       支持
interval   拒绝，提示改用 cron
date       拒绝，提示改用 cron
```

不会静默把 interval/date 降级成错误语义。

## 9. 当前未做

```text
APScheduler 不再启动
手动执行/日志映射仍需继续验证
```

这是有意为之：先验证进程内 DBOS，再切执行层。
