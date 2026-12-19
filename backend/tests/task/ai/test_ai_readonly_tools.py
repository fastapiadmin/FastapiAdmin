"""AI 只读工具回归测试。

固化：
1. 工具清单只含「查询类」且签名里**没有**闭包参数（auth/redis 不能变成模型要填的参数）；
2. 工具内部出错返回 ``{"error": ...}`` 而不是抛异常；
3. 工厂确实把工具注入 Agent；ChatService 的开关关闭时零行为变化。
"""

import inspect
from types import SimpleNamespace
from typing import Any

import pytest

from app.core.exceptions import CustomException
from app.modules.task.ai import tools as ai_tools_pkg
from app.modules.task.ai.chat.service import ChatService
from app.modules.task.ai.tools import registry as registry_module
from app.modules.task.ai.tools.registry import build_readonly_tools


class _FakeRedis:
    def __init__(self, keys: list[str] | None = None) -> None:
        self.keys = keys or []
        self.connection_pool = SimpleNamespace(connection_kwargs={"db": 0})

    async def scan(self, cursor: int = 0, match: str = "*", count: int = 100) -> tuple[int, list[str]]:
        return 0, self.keys

    def pipeline(self, transaction: bool = False) -> Any:
        key_count = len(self.keys)

        class _Pipe:
            async def __aenter__(self) -> "_Pipe":
                return self

            async def __aexit__(self, *args: Any) -> bool:
                return False

            def type(self, key: str) -> None:
                return None

            def ttl(self, key: str) -> None:
                return None

            async def execute(self) -> list[Any]:
                return ["string", -1] * key_count

        return _Pipe()

    async def aclose(self) -> None:
        return None


@pytest.fixture(autouse=True)
def current_identity(monkeypatch):
    async def load(user_id):
        return SimpleNamespace(user=SimpleNamespace(id=user_id, is_superuser=True), permissions=[])

    monkeypatch.setattr("app.modules.task.ai.management.auth.load_auth_for_user", load)


def _authorized_tools(redis=None):
    auth = SimpleNamespace(
        user=SimpleNamespace(id=7, is_superuser=False),
        permissions=[
            "module_monitor:server:query",
            "module_monitor:cache:query",
            "module_task:cronjob:job:query",
            "module_system:user:query",
            "module_system:role:query",
            "module_task:ai:chat:query",
            "module_task:workflow:query",
            "module_system:notice:query",
            "module_system:dept:query",
            "module_system:menu:query",
            "module_system:dict_type:query",
            "module_monitor:online:query",
        ],
    )
    return build_readonly_tools(auth, redis)


def test_tool_list_is_readonly_and_has_no_injected_params() -> None:
    tools = _authorized_tools()  # type: ignore[arg-type]
    assert [tool.name for tool in tools] == [
        "server_status",
        "cron_jobs",
        "list_users",
        "list_roles",
        "list_tickets",
        "list_workflows",
        "list_notices",
        "list_departments",
        "list_menus",
        "list_dict_types",
        "list_job_logs",
        "list_online_users",
        "search_knowledge",
        "redis_keys",
        "query_metric",
    ]
    forbidden = {"auth", "self", "cls", "redis", "db"}
    expected_permissions = {
        "server_status": "module_monitor:server:query",
        "cron_jobs": "module_task:cronjob:job:query",
        "list_users": "module_system:user:query",
        "list_roles": "module_system:role:query",
        "list_tickets": "module_task:ai:chat:query",
        "list_workflows": "module_task:workflow:query",
        "list_notices": "module_system:notice:query",
        "list_departments": "module_system:dept:query",
        "list_menus": "module_system:menu:query",
        "list_dict_types": "module_system:dict_type:query",
        "list_job_logs": "module_task:cronjob:job:query",
        "list_online_users": "module_monitor:online:query",
        "search_knowledge": "module_task:ai:chat:query",
        "redis_keys": "module_monitor:cache:query",
        "query_metric": "module_task:ai:chat:query",
    }
    for tool in tools:
        assert tool.description.strip()
        assert tool.permission == expected_permissions[tool.name]
        assert tool.risk == "read"
        assert tool.requires_confirmation is False
        params = set(inspect.signature(tool.func).parameters)
        assert not (params & forbidden), f"{tool.name} 的签名泄露了闭包参数: {params & forbidden}"


async def test_redis_keys_returns_names_only() -> None:
    tools = {tool.name: tool for tool in _authorized_tools(_FakeRedis(["a:1", "b:2"]))}  # type: ignore[arg-type]
    result = await tools["redis_keys"].func(pattern="a*", limit=10)
    assert result["keys"] == ["a:1", "b:2"]


async def test_redis_keys_without_redis_returns_error() -> None:
    tools = {tool.name: tool for tool in _authorized_tools()}  # type: ignore[arg-type]
    result = await tools["redis_keys"].func()
    assert "error" in result


async def test_server_status_error_is_converted(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _boom() -> Any:
        raise RuntimeError("psutil broken")

    monkeypatch.setattr(registry_module.ServerService, "get_server_monitor_info", staticmethod(_boom))
    tools = {tool.name: tool for tool in _authorized_tools()}  # type: ignore[arg-type]
    result = await tools["server_status"].func()
    assert "error" in result and "psutil broken" not in result["error"]


async def test_cron_jobs_returns_compact_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import nullcontext
    from unittest.mock import AsyncMock, Mock

    row = SimpleNamespace(job_name="sync", trigger_type="cron", next_run_time="2026-01-01 00:00", status=0)
    page = AsyncMock(return_value=SimpleNamespace(items=[row]))
    monkeypatch.setattr(registry_module, "JobService", Mock(return_value=SimpleNamespace(get_job_log_page=page)))
    monkeypatch.setattr(registry_module, "async_db_session", nullcontext)
    tools = {tool.name: tool for tool in _authorized_tools()}  # type: ignore[arg-type]
    rows = await tools["cron_jobs"].func(limit=5)
    assert rows == [{"job_name": "sync", "trigger_type": "cron", "next_run_time": "2026-01-01 00:00", "status": 0}]


def test_agno_factory_injects_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.utils import ai_factory as factory_module

    captured: dict[str, Any] = {}

    class _FakeAgent:
        def __init__(self, **kwargs: Any) -> None:
            captured["agent"] = kwargs

    class _FakeTeam:
        def __init__(self, **kwargs: Any) -> None:
            captured["team"] = kwargs

    class _FakeModel:
        def __init__(self, **kwargs: Any) -> None:
            captured["model"] = kwargs

    monkeypatch.setattr(factory_module, "Agent", _FakeAgent)
    monkeypatch.setattr(factory_module, "Team", _FakeTeam)
    monkeypatch.setattr(factory_module, "OpenAILike", _FakeModel)

    def _tool() -> str:
        return "ok"

    factory_module.AgnoFactory().create_agent("u1", "t1", "s1", tools=[_tool])
    assert captured["agent"]["tools"] == [_tool]


def test_chat_service_tools_switch_off_keeps_behavior() -> None:
    service = ChatService.__new__(ChatService)
    setattr(
        service,
        "auth",
        SimpleNamespace(
            user=SimpleNamespace(is_superuser=True, username="root"),
            permissions=[
                "module_monitor:server:query",
                "module_monitor:cache:query",
                "module_task:cronjob:job:query",
            ],
        ),
    )
    setattr(service, "redis", None)
    assert service._chat_tools(False) == []
    enabled = service._chat_tools(True)
    assert len(enabled) == 20
    assert all(callable(item) or hasattr(item, "requires_confirmation") for item in enabled)


def test_ai_tools_router_exposes_tools_listing() -> None:
    from fastapi.routing import iter_route_contexts

    from app.modules.task.ai.chat.controller import ChatRouter

    # FastAPI 的 include_router 是惰性的：要遍历合并后的真实路由，需用 iter_route_contexts。
    assert any(str(ctx.path or "").endswith("/tools") for ctx in iter_route_contexts(ChatRouter.routes))
    assert ai_tools_pkg is not None


@pytest.mark.parametrize("missing", [CustomException(msg="x")])
def test_guard_rejects_hallucinated_signature_param(missing: Exception) -> None:
    """guard 自检：若签名里出现闭包参数，构造工具时应直接失败（防止回归）。"""
    from app.modules.task.ai.tools.registry import _assert_no_injected_params

    async def _bad_tool(auth: Any) -> str:  # noqa: ANN401 - 故意模拟泄漏
        return "x"

    spec = registry_module.ReadonlyToolSpec("bad", "bad tool", _bad_tool)
    with pytest.raises(RuntimeError):
        _assert_no_injected_params([spec])
    assert isinstance(missing, Exception)


def test_readonly_tools_require_matching_permissions() -> None:
    auth = SimpleNamespace(user=SimpleNamespace(is_superuser=False), permissions=["module_monitor:server:query"])
    assert [tool.name for tool in build_readonly_tools(auth, None)] == ["server_status"]
    superuser = SimpleNamespace(user=SimpleNamespace(is_superuser=True), permissions=[])
    assert len(build_readonly_tools(superuser, None)) == 15


async def test_audit_wrapper_records_result(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.task.ai.tools import audit as audit_module

    captured: dict[str, Any] = {}

    async def _write(auth, **kwargs):
        captured.update(kwargs)

    async def _tool(value: int) -> int:
        return value + 1

    spec = registry_module.ReadonlyToolSpec(
        "demo", "demo tool", _tool, permission="module_task:ai:chat:query"
    )
    monkeypatch.setattr(audit_module, "write_tool_audit", _write)
    wrapped = audit_module.audit_tool(
        spec,
        SimpleNamespace(user=SimpleNamespace(username="u")),
        session_id="session-1",
    )
    assert await wrapped(1) == 2
    assert captured["tool_name"] == "demo"
    assert captured["result"] == 2
    assert captured["error"] is None
    assert captured["session_id"] == "session-1"


async def test_metric_audit_codes(monkeypatch):
    from contextlib import nullcontext

    from app.modules.task.ai.tools import audit

    codes = []
    session = SimpleNamespace(begin=nullcontext, add=lambda row: codes.append(row.response_code))
    monkeypatch.setattr(audit, "async_db_session", lambda: nullcontext(session))
    monkeypatch.setattr(registry_module, "async_db_session", nullcontext)
    auth = SimpleNamespace(user=SimpleNamespace(id=1, is_superuser=False), permissions=["module_task:ai:chat:query", "module_monitor:online:query"])
    current = SimpleNamespace(user=auth.user, permissions=auth.permissions.copy())

    async def load(user_id):
        return current

    monkeypatch.setattr("app.modules.task.ai.management.auth.load_auth_for_user", load)
    spec = next(s for s in build_readonly_tools(auth, None) if s.name == "query_metric")
    tool = audit.audit_tool(spec, auth)
    await tool()
    current.permissions.remove("module_monitor:online:query")
    assert "error" in await tool("login_overview")
    current.permissions.append("module_monitor:online:query")
    result = await tool("login_overview")
    assert codes == [200, 403, 500]
    assert "Redis" not in result["error"]
