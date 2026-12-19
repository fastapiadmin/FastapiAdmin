"""AI 只读工具注册与签名守卫。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.modules.task.ai.tools import registry as r


@pytest.fixture(autouse=True)
def current_identity(monkeypatch):
    async def load(user_id):
        return SimpleNamespace(user=SimpleNamespace(id=user_id, is_superuser=True), permissions=[])

    monkeypatch.setattr("app.modules.task.ai.management.auth.load_auth_for_user", load)


def _auth():
    return SimpleNamespace(user=SimpleNamespace(id=7, is_superuser=True), permissions=[])


def test_build_tools_names_and_signatures() -> None:
    tools = r.build_readonly_tools(_auth(), redis=None)
    assert [t.name for t in tools] == ["server_status", "cron_jobs", "list_users", "list_roles", "list_tickets", "list_workflows", "list_notices", "list_departments", "list_menus", "list_dict_types", "list_job_logs", "list_online_users", "search_knowledge", "redis_keys", "query_metric"]


def test_injected_param_guard() -> None:
    def bad(auth): ...
    with pytest.raises(RuntimeError, match="闭包参数"):
        r._assert_no_injected_params([r.ReadonlyToolSpec("bad", "x", bad)])


async def test_redis_keys_without_redis() -> None:
    tools = {t.name: t for t in r.build_readonly_tools(_auth(), redis=None)}
    assert await tools["redis_keys"].func() == {"error": "Redis 不可用"}


async def test_server_status_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fail(): raise RuntimeError("x")
    monkeypatch.setattr(r.ServerService, "get_server_monitor_info", staticmethod(fail))
    tools = {t.name: t for t in r.build_readonly_tools(_auth())}
    out = await tools["server_status"].func()
    assert out["error"].startswith("查询服务器状态失败")


async def test_cron_jobs_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class DB:
        async def execute(self, stmt): raise RuntimeError("x")
    class Ctx:
        async def __aenter__(self): return DB()
        async def __aexit__(self, *a): return False
    monkeypatch.setattr(r, "async_db_session", lambda: Ctx())
    tools = {t.name: t for t in r.build_readonly_tools(_auth())}
    out = await tools["cron_jobs"].func()
    assert out[0]["error"].startswith("列出定时任务失败")


async def test_redis_keys_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace
    class B:
        @staticmethod
        async def scan_keys(redis,db,pattern,count):
            return SimpleNamespace(keys=[SimpleNamespace(key="k1")],cursor="c")
    monkeypatch.setattr(r,"RedisBrowserService",B)
    tools={t.name:t for t in r.build_readonly_tools(_auth(),redis=object())}
    out=await tools["redis_keys"].func("a*",5)
    assert out=={"keys":["k1"],"cursor":"c"}


async def test_cron_jobs_tool(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import nullcontext
    from unittest.mock import AsyncMock, Mock

    row = SimpleNamespace(job_name="j", trigger_type="cron", next_run_time=None, status=0)
    page = AsyncMock(return_value=SimpleNamespace(items=[row]))
    monkeypatch.setattr(r, "JobService", Mock(return_value=SimpleNamespace(get_job_log_page=page)))
    monkeypatch.setattr(r, "async_db_session", nullcontext)
    tools={t.name:t for t in r.build_readonly_tools(_auth())}
    out=await tools["cron_jobs"].func(10)
    assert out[0]["job_name"]=="j" and out[0]["trigger_type"]=="cron"
