"""认证必须使用独立短会话：慢请求处理阶段不应继续占用数据库连接。"""

from __future__ import annotations

from fastapi.dependencies.utils import get_dependant

import app.core.dependencies as dependencies
from app.core.base_schema import AuthSchema


async def test_get_current_user_closes_session_before_return(monkeypatch) -> None:
    events: list[str] = []

    class FakeSession:
        async def __aenter__(self):
            events.append("open")
            return object()

        async def __aexit__(self, *exc):
            events.append("close")
            return False

    def fake_session_factory():
        return FakeSession()

    async def fake_authenticate(token, db, redis):
        events.append("authenticate")
        return AuthSchema(permissions=["module_task:ai:chat:query"])

    monkeypatch.setattr(dependencies, "async_db_session", fake_session_factory)
    monkeypatch.setattr(dependencies, "_authenticate", fake_authenticate)

    result = await dependencies.get_current_user(redis=object(), token="access-token")

    assert result.permissions == ["module_task:ai:chat:query"]
    assert events == ["open", "authenticate", "close"]


def test_current_user_does_not_depend_on_request_db_getter() -> None:
    """鉴权只做短查询；请求级会话应由真正需要数据库的端点自行声明。"""
    dependant = get_dependant(path="/", call=dependencies.get_current_user)
    calls = [dep.call for dep in dependant.dependencies]

    assert dependencies.redis_getter in calls
    assert dependencies.db_getter not in calls


def test_model_probe_routes_use_ai_concurrency_limiter() -> None:
    from app.modules.task.ai.chat import model_router

    paths = {"/model/available", "/model/test"}
    routes = [route for route in model_router.router.routes if getattr(route, "path", "") in paths]

    assert {route.path for route in routes} == paths
    for route in routes:
        assert any(getattr(dep, "concurrency", None) is not None for dep in route.dependant.dependencies)
