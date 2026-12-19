"""P0-3 受控数据分析：metrics 白名单语义层与 query_metric 工具测试。"""

import json
from types import SimpleNamespace

import pytest
from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.modules.task.ai.tools import metrics as metrics_mod
from app.modules.task.ai.tools.registry import build_readonly_tools


def _auth(permissions: list[str] | None = None, is_superuser: bool = False) -> SimpleNamespace:
    return SimpleNamespace(
        user=SimpleNamespace(id=1, is_superuser=is_superuser),
        permissions=list(permissions or []),
    )


def test_metric_registry_is_whitelisted():
    """指标只有白名单里这四个，不存在任意表/列入口。"""
    assert set(metrics_mod.METRICS) == {"ticket_status", "user_summary", "login_overview", "job_status"}
    for spec in metrics_mod.METRICS.values():
        assert spec.permission
        assert spec.title and spec.description


def test_available_metrics_filters_by_permission():
    auth = _auth(["module_system:user:query"])
    assert [m["code"] for m in metrics_mod.available_metrics(auth)] == ["user_summary"]
    # 没有指标权限时清单为空
    assert metrics_mod.available_metrics(_auth(["module_task:ai:chat:query"])) == []
    # 超管可见全部
    assert {m["code"] for m in metrics_mod.available_metrics(_auth(is_superuser=True))} == set(metrics_mod.METRICS)


async def test_run_metric_rejects_unknown_and_unauthorized():
    auth = _auth(["module_task:ai:chat:query"])
    with pytest.raises(ValueError, match="未知指标"):
        await metrics_mod.run_metric(auth, None, None, "drop_table")
    with pytest.raises(PermissionError, match="无权查看指标"):
        await metrics_mod.run_metric(auth, None, None, "ticket_status")


async def test_ticket_status_metric_aggregates(monkeypatch):
    from app.modules.system.ticket.crud import TicketCRUD
    from app.modules.system.ticket.service import TicketService

    async def fake_stats(self):
        return SimpleNamespace(pending=3, processing=2, done=1)

    async def fake_count(self, **kwargs):
        assert kwargs.get("status") == ("eq", 3)
        return 4

    monkeypatch.setattr(TicketService, "stats", fake_stats)
    monkeypatch.setattr(TicketCRUD, "count", fake_count)

    result = await metrics_mod.run_metric(_auth(["module_system:ticket:query"]), object(), None, "ticket_status")
    assert result["metric"] == "ticket_status"
    assert result["days"] == 7
    assert result["total"] == 10
    counts = {item["status"]: item["count"] for item in result["counts"]}
    assert counts == {"待处理": 3, "处理中": 2, "已完成": 1, "已关闭": 4}
    assert "data_scope" in result["scope"]


@pytest.fixture
async def metric_db():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    queries = []

    @event.listens_for(engine.sync_engine, "before_cursor_execute")
    def capture(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("SELECT"):
            queries.append(statement)

    try:
        async with AsyncSession(engine) as db:
            yield db, queries
    finally:
        await engine.dispose()


@pytest.mark.parametrize("columns", [[], ["name"], ["status"], ["created_time"], None])
async def test_user_summary_metric_aggregates(metric_db, columns):
    db, queries = metric_db
    config = {} if columns is None else {"/system/user": columns}
    await db.execute(text("CREATE TABLE sys_role AS SELECT 1 id, 0 status, 0 is_deleted, 1 data_scope, :config column_permissions"), {"config": json.dumps(config)})
    await db.execute(text("CREATE TABLE sys_user_roles AS SELECT 1 user_id, 1 role_id"))
    await db.execute(text("CREATE TABLE sys_user AS SELECT 1 id, 0 status, 0 is_deleted, CURRENT_TIMESTAMP created_time UNION ALL SELECT 2, 1, 0, CURRENT_TIMESTAMP"))
    result = await metrics_mod.run_metric(_auth(["module_system:user:query"]), db, None, "user_summary", days=30)
    assert result["total"] == 1 and result["days"] == 30
    sql = " ".join(queries)
    if columns is None or "status" in columns:
        assert result["enabled"] == 1 and result["disabled"] == 0
    else:
        assert "enabled" not in result and "disabled" not in result
        assert "sys_user.status" not in sql
    if columns is None or "created_time" in columns:
        assert result["new_in_window"] == 1
    else:
        assert "new_in_window" not in result and "sys_user.created_time" not in sql


async def test_job_status_metric_aggregates(metric_db):
    db, queries = metric_db
    await db.execute(text("CREATE TABLE task_corn_job (id INTEGER PRIMARY KEY, status INTEGER, created_time DATETIME, is_deleted INTEGER)"))
    await db.execute(text("INSERT INTO task_corn_job(status, created_time, is_deleted) VALUES (2,CURRENT_TIMESTAMP,0),(2,CURRENT_TIMESTAMP,0),(3,CURRENT_TIMESTAMP,1),(4,'2000-01-01',0),(5,'2999-01-01',0)"))
    result = await metrics_mod.run_metric(_auth(["module_task:cronjob:job:query"]), db, None, "job_status", days=999)
    assert result["days"] == 90
    assert result["total"] == 2
    assert [item["count"] for item in result["counts"]] == [0, 0, 2, 0, 0, 0]
    assert len(queries) == 1
    assert [item["status"] for item in result["counts"]] == [
        "待执行",
        "执行中",
        "成功",
        "失败",
        "超时",
        "已取消",
    ]


async def test_login_overview_metric_aggregates(monkeypatch):
    from app.modules.monitor.online.schema import OnlineOverviewSchema
    from app.modules.monitor.online.service import OnlineService

    async def fake_get_overview(db, redis):
        return OnlineOverviewSchema(online_sessions=5, online_users=3, today_login_count=10)

    monkeypatch.setattr(OnlineService, "get_overview", fake_get_overview)

    result = await metrics_mod.run_metric(_auth(["module_monitor:online:query"]), object(), object(), "login_overview")
    assert result["data"]["online_sessions"] == 5
    assert result["data"]["online_users"] == 3
    assert result["data"]["today_login_count"] == 10

    with pytest.raises(RuntimeError, match="Redis"):
        await metrics_mod.run_metric(_auth(["module_monitor:online:query"]), object(), None, "login_overview")


@pytest.fixture
def current_access(monkeypatch):
    current = _auth(["module_task:ai:chat:query", "module_system:user:query"])

    async def load(user_id):
        assert user_id == current.user.id
        return current

    monkeypatch.setattr("app.modules.task.ai.management.auth.load_auth_for_user", load)
    return current


async def test_query_metric_tool_lists_available_metrics(current_access):
    auth = _auth(["module_task:ai:chat:query", "module_system:user:query"])
    tools = {spec.name: spec for spec in build_readonly_tools(auth, None)}
    assert "query_metric" in tools
    spec = tools["query_metric"]
    assert spec.permission == "module_task:ai:chat:query"

    result = await spec.func()
    assert [item["code"] for item in result["metrics"]] == ["user_summary"]
    assert "hint" in result


def test_query_metric_tool_requires_chat_query_permission():
    """有指标权限但没有 AI 聊天权限时，不注册 query_metric 工具。"""
    auth = _auth(["module_system:user:query"])
    names = {spec.name for spec in build_readonly_tools(auth, None)}
    assert "query_metric" not in names
    assert "query_metric" not in {spec.name for spec in build_readonly_tools(_auth(), None)}


async def test_query_metric_tool_reports_errors_for_unknown_metric(current_access):
    auth = _auth(["module_task:ai:chat:query"])
    tools = {spec.name: spec for spec in build_readonly_tools(auth, None)}
    # 没有任何指标权限时 query_metric 不注册
    assert "query_metric" not in tools

    auth = _auth(["module_task:ai:chat:query", "module_system:user:query"])
    spec = {item.name: item for item in build_readonly_tools(auth, None)}["query_metric"]
    result = await spec.func("drop_table")
    assert "error" in result
    assert "metrics" in result


async def test_agno_metric_description_and_revocation(current_access):
    from agno.tools.function import Function

    auth = _auth(["module_task:ai:chat:query", "module_system:user:query"])
    spec = next(s for s in build_readonly_tools(auth, None) if s.name == "query_metric")
    function = Function.from_callable(spec.func)
    assert "user_summary" in function.description and "job_status" not in function.description
    current_access.permissions.remove("module_task:ai:chat:query")
    assert "error" in await function.entrypoint()
