"""本地配置自检：经过真实路由和权限依赖，不连接外部服务。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.config.setting import settings
from app.core.dependencies import get_current_user, redis_getter
from app.core.exceptions import CustomException
from app.modules.task.ai.chat import model_router, service
from app.modules.task.ai.management.service import AiMcpService


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["empty", "chat", "system", "denied", "limited", "error"])
async def test_local_readiness(monkeypatch, case):
    app = FastAPI()
    app.include_router(model_router.router)
    permissions = [] if case == "denied" else ["module_task:ai:chat:query"]
    if case not in {"denied", "limited"}:
        permissions.append("module_task:ai:mcp:query")
    auth = SimpleNamespace(user=SimpleNamespace(id=13, is_superuser=False), permissions=permissions)
    app.dependency_overrides[get_current_user] = lambda: auth
    app.dependency_overrides[redis_getter] = lambda: object()
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "fake-secret" if case == "system" else "")
    monkeypatch.setattr(settings, "OPENAI_BASE_URL", "https://model.invalid")
    monkeypatch.setattr(settings, "OPENAI_MODEL", "fake-model")
    monkeypatch.setattr(settings, "VECTOR_DATABASE_URL", "postgresql://vector.invalid/db" if case == "system" else "")
    config = {"base_url": "https://private.invalid", "api_key": "fake-secret", "model_id": "fake-model"}
    active = AsyncMock(return_value=config if case == "chat" else None)
    monkeypatch.setattr(service, "get_user_model_config", active)
    page = AsyncMock(return_value=SimpleNamespace(items=[SimpleNamespace(status=0)] if case == "system" else []))
    if case == "error":
        page.side_effect = RuntimeError("fake-secret")
    monkeypatch.setattr(AiMcpService, "page", page)
    probe = AsyncMock(side_effect=AssertionError("unexpected external probe"))
    for module in (model_router, service):
        monkeypatch.setattr(module, "probe_model_connection", probe)
        monkeypatch.setattr(module, "probe_available_models", probe)
    monkeypatch.setattr(AiMcpService, "test", probe, raising=False)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://local") as client:
        if case == "denied":
            with pytest.raises(CustomException, match="无权限"):
                await client.get("/readiness")
            active.assert_not_called()
        else:
            response = await client.get("/readiness")
            assert response.status_code == 200
            assert response.json()["data"] == {
                "chat": "configured" if case in {"chat", "system"} else "missing",
                "knowledge": "configured" if case == "system" else "missing",
                "mcp": "unknown" if case in {"limited", "error"} else "configured" if case == "system" else "missing",
            }
            assert "fake-secret" not in response.text and ".invalid" not in response.text
    if case in {"limited", "denied"}:
        page.assert_not_called()
    assert probe.call_count == 0
