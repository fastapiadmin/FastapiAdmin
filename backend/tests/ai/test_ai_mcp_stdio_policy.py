"""MCP stdio 命令执行的默认关闭策略。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.modules.ai.management.schema import AiMcpCreateSchema, AiMcpUpdateSchema
from app.modules.ai.management.service import AiMcpService


def test_mcp_stdio_is_disabled_by_default(monkeypatch) -> None:
    from app.modules.ai.mcp_policy import ensure_mcp_stdio_allowed

    assert settings.AI_MCP_ALLOW_STDIO is False
    with pytest.raises(CustomException, match="MCP stdio"):
        ensure_mcp_stdio_allowed()
    ensure_mcp_stdio_allowed("streamable-http")
    monkeypatch.setattr(settings, "AI_MCP_ALLOW_STDIO", True)
    ensure_mcp_stdio_allowed()


async def test_mcp_create_rejects_stdio_when_disabled() -> None:
    service = AiMcpService(None, None)
    data = AiMcpCreateSchema(name="本地", code="local", transport="stdio", command="echo")
    with pytest.raises(CustomException, match="MCP stdio"):
        await service.create(data)


async def test_mcp_update_rejects_stdio_when_disabled() -> None:
    service = AiMcpService(None, None)
    data = AiMcpUpdateSchema(name="本地", code="local", transport="stdio", command="echo")
    with pytest.raises(CustomException, match="MCP stdio"):
        await service.update(1, data)


async def test_mcp_test_connection_rejects_stdio_when_disabled(monkeypatch) -> None:
    class FakeCRUD:
        def __init__(self, auth, db) -> None:
            pass

        async def get_or_404(self, id: int) -> SimpleNamespace:
            return SimpleNamespace(
                transport="stdio",
                command="echo",
                allowed_tools=None,
                timeout_seconds=10,
                url=None,
            )

    monkeypatch.setattr("app.modules.ai.management.service.AiMcpCRUD", FakeCRUD)
    service = AiMcpService(None, None)
    with pytest.raises(CustomException, match="MCP stdio"):
        await service.test_connection(1)
