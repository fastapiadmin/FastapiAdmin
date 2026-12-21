"""MCP 传输安全策略。"""

from app.config.setting import settings
from app.core.exceptions import CustomException


def ensure_mcp_stdio_allowed(transport: str = "stdio") -> None:
    """默认禁止通过 MCP stdio 在服务端执行本地命令。"""
    if transport != "stdio" or settings.AI_MCP_ALLOW_STDIO:
        return
    raise CustomException(
        msg="未启用 MCP stdio 本地命令执行；请改用远程 MCP，或在服务端显式设置 AI_MCP_ALLOW_STDIO=true"
    )
