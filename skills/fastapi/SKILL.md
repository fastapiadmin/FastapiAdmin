---
name: "fastapi"
description: "Use when working on the FastapiAdmin backend: FastAPI routers, async SQLAlchemy models/CRUD/services, Pydantic schemas, permissions, Redis, Alembic migrations, startup discovery, integration tests, or backend module/codegen conventions."
---

# FastAPI 后端开发技能

适用：`backend/`（FastAPI + async SQLAlchemy + Alembic + Pydantic v2 + Redis + MySQL/PostgreSQL/SQLite）。

完整项目约定：`../fastapiadmin-dev/SKILL.md` §3、§5、§8。

## 1. 模块结构

```text
backend/app/modules/<模块>/<功能>/
├─ controller.py   # APIRouter + Security + response_model
├─ service.py      # 业务编排
├─ crud.py         # 数据访问
├─ model.py        # SQLAlchemy model
├─ schema.py       # Pydantic
└─ plugin.toml     # 模块元信息
```

可插拔/示例模块放 `app/plugin/`，结构与 modules 相同。路由必须注册到 `app/api/v1/routers.py`。

## 2. 接口约定

- 成功统一 `SuccessResponse(data=..., msg=...)`，并声明 `response_model=ResponseSchema[T]`。
- 业务错误抛 `CustomException`，不要直接返回裸 dict 错误。
- 权限用 `Security(AuthPermission(["模块:资源:操作"]))`。
- 需要操作日志的路由使用 `OperationLogRoute`。
- 分页统一 `page_no/page_size`，返回列表 + total；前端对应 `PageResult<T>`。
- 不要在 controller 写复杂查询；放 service/crud。

## 3. 数据与迁移

- async SQLAlchemy session 通过依赖注入获取，不手建 engine/session。
- 改 `model.py` 后必须生成并执行迁移：

```bash
cd backend
uv run main.py revision -m "说明"
uv run main.py upgrade --env=dev
```

- 菜单、角色、按钮权限等种子数据在 `backend/sql/*.json`；改菜单权限要同步前端标识和迁移/种子。
- 新模块/插件启动时由 `app/core/discover.py` 发现；改完后端模块必须重启，dev reload 不会重新发现新模块。

## 4. 配置与基建

- 配置：`app/config/setting.py` + `backend/env/.env`；模板 `env/.env.example`。
- 数据库/Redis/DBOS 在 `app/__init__.py` lifespan 初始化；DBOS 系统库使用独立 `DBOS_SYSTEM_DATABASE_URL`。
- 日志：`loguru`，占位符用 `{}`，不要 f-string 拼日志。
- 异常、响应、分页、权限、加密等优先复用 `app/core/` 和 `app/utils/`。
- AI 模块的会话表初始化在 `task.ai.chat.crud.init_agno_tables`；用户删除时要清理模型配置（`purge_user_model_configs`）。

## 5. 测试

```bash
cd backend
uv run pytest
RUN_INTEGRATION=1 uv run pytest tests/test_integration_gencode_pg.py -q
```

- 单元测试不依赖真实外部服务；集成测试显式用 `RUN_INTEGRATION=1`。
- 覆盖合法/非法/空值/边界/权限/失败路径。
- 改 CRUD/service 优先补 service 层测试；改 controller 补权限/响应测试。

## 6. 常见坑

- 不要用 `{% for %}` + `{% set %}` 累计 Jinja 标志；for 作用域会隔离，改用过滤器一次计算。
- 静态前端托管检查与挂载必须用同一个 `path_conf.FRONTEND_DIST_DIR`。
- 代码生成产物生成后要重启后端，动态路由才生效。
- 写操作注意 `DEMO_ENABLE`，演示环境会统一拦截；登录类白名单接口在 `setting.py` 的 `WHITE_API_LIST_PATH` 维护。
- 定时/工作流统一走 DBOS：cron schedule、workflow/step、queue 和原生状态查询；不要重新引入 APScheduler。
- workflow 内禁止直接取系统时间；用 DBOS step 时钟。业务失败要抛异常让 DBOS 状态为 `ERROR`，同时用 event 保留业务结果。
- 历史清理使用 `uv run main.py dbos-cleanup --dry-run`；版本查看/提升使用 `uv run main.py dbos-versions`。
- 画布含 `approval` 节点时必须用异步启动 `POST /orchestration/start/{id}` 并轮询 `GET /orchestration/run/{run_id}`；审批通过/拒绝用 `POST /orchestration/workflow/{workflow_id}/approve`，不要把同步 `/run` 当作等待审批的接口。
- 迁移里避免 MySQL 保留字（如 `order`）和目标表自引用子查询问题。

## 7. 验证顺序

```text
uv run ruff check app（已知 common/enums.py 的 UP042 基线除外）
uv run pytest
RUN_INTEGRATION=1 ...（涉及数据库/代码生成时）
启动 main.py，确认迁移/Redis/DBOS（scheduler、queue）日志
```
