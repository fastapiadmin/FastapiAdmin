"""MCP Server 配置校验测试。"""

import pytest
from pydantic import ValidationError

from app.modules.task.ai.management.schema import AiMcpCreateSchema


def test_mcp_stdio_requires_command() -> None:
    with pytest.raises(ValidationError):
        AiMcpCreateSchema(name="本地", code="local", transport="stdio")
    assert AiMcpCreateSchema(name="本地", code="local", transport="stdio", command="echo").command == "echo"


def test_mcp_http_requires_url() -> None:
    with pytest.raises(ValidationError):
        AiMcpCreateSchema(name="远程", code="remote", transport="streamable-http")
    row = AiMcpCreateSchema(name="远程", code="remote", transport="streamable-http", url="https://example.com/mcp")
    assert row.url == "https://example.com/mcp"


def test_mcp_tool_permissions_require_allowlist() -> None:
    with pytest.raises(ValidationError):
        AiMcpCreateSchema(
            name="远程",
            code="remote",
            transport="streamable-http",
            url="https://example.com/mcp",
            tool_permissions={"echo": "module_task:ai:mcp:query"},
        )


def test_mcp_tool_permission_filter() -> None:
    from types import SimpleNamespace

    from app.core.base_schema import AuthSchema
    from app.modules.task.ai.management.service import AiTeamService

    server = SimpleNamespace(
        allowed_tools=["echo", "write"],
        tool_permissions={"echo": "module_task:ai:mcp:query", "write": "module_task:ai:mcp:delete"},
    )
    user = AuthSchema(
        user=SimpleNamespace(id=1, username="u", is_superuser=False),
        permissions=["module_task:ai:mcp:query"],
    )
    service = AiTeamService(user, None)
    assert service._permitted_mcp_tools(server) == ["echo"]
    super_user = AuthSchema(user=SimpleNamespace(id=2, username="s", is_superuser=True))
    assert AiTeamService(super_user, None)._permitted_mcp_tools(server) == ["echo", "write"]
