"""MCP 配置连接测试的权限与地址校验回归。"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.dependencies import AuthPermission
from app.modules.ai.management.controller import AiManagementRouter
from app.modules.ai.management.schema import AiMcpCreateSchema


def _route_permissions(path: str, method: str) -> set[str]:
    for route in AiManagementRouter.routes:
        if route.path != path or method not in (route.methods or ()):
            continue
        permissions: set[str] = set()
        for dependency in route.dependant.dependencies:
            call = getattr(dependency, "call", None)
            if isinstance(call, AuthPermission):
                permissions.update(call.permissions)
        return permissions
    raise AssertionError(f"route not found: {method} {path}")


def test_mcp_connection_test_uses_update_permission() -> None:
    """连接测试会启动/访问外部 MCP 服务，不能仅凭只读 query 权限触发。"""
    assert _route_permissions("/ai/management/mcp/{id}/test", "POST") == {"module_task:ai:mcp:update"}


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/mcp",
        "file:///etc/passwd",
        "javascript:alert(1)",
        "example.com/mcp",
        "http://",
    ],
)
def test_mcp_http_url_rejects_non_http_scheme(url: str) -> None:
    with pytest.raises(ValidationError):
        AiMcpCreateSchema(name="远程", code="remote", transport="streamable-http", url=url)


@pytest.mark.parametrize("url", ["http://localhost:3000/mcp", "https://example.com/mcp"])
def test_mcp_http_url_accepts_http_and_https(url: str) -> None:
    schema = AiMcpCreateSchema(name="远程", code="remote", transport="streamable-http", url=f"  {url}  ")
    assert schema.url == url
