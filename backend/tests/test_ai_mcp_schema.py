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
