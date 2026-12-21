"""AI 模型探测与 MCP 连接测试的出站地址防护回归。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.exceptions import CustomException
from app.modules.ai.chat import service as chat_service


async def test_probe_available_models_blocks_loopback() -> None:
    with pytest.raises(CustomException, match="不允许访问"):
        await chat_service.probe_available_models("http://127.0.0.1:11434/v1", "k")


async def test_probe_model_connection_blocks_loopback() -> None:
    with pytest.raises(CustomException, match="不允许访问"):
        await chat_service.probe_model_connection("http://127.0.0.1:11434/v1", "k", "m")


async def test_mcp_connection_test_blocks_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as management_service

    class _FakeCRUD:
        def __init__(self, *args, **kwargs) -> None:
            pass

        async def get_or_404(self, **kwargs):
            return SimpleNamespace(
                id=1,
                transport="streamable-http",
                url="http://127.0.0.1:11434/mcp",
                command=None,
                allowed_tools=[],
                timeout_seconds=10,
            )

    monkeypatch.setattr(management_service, "AiMcpCRUD", _FakeCRUD)
    svc = management_service.AiMcpService(
        SimpleNamespace(user=SimpleNamespace(is_superuser=True)), object()
    )
    with pytest.raises(CustomException, match="不允许访问"):
        await svc.test_connection(1)
