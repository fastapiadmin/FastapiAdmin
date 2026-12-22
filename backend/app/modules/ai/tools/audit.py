"""AI 工具调用审计：复用现有操作日志表，记录谁通过 AI 调用了什么工具。"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.core.logger import logger


def _error_code(error: str | None) -> int:
    return {"PermissionError": 403, "CancelledError": 499}.get(error, 500 if error else 200)


async def write_tool_audit(
    auth: AuthSchema,
    *,
    tool_name: str,
    arguments: dict[str, Any],
    result: Any,
    elapsed: float,
    error: str | None = None,
    confirmed: bool = False,
    session_id: str | None = None,
) -> None:
    """写操作日志；审计失败只告警，不影响 AI 回答。"""
    from app.modules.system.log.model import OperationLogModel

    user = getattr(auth, "user", None)
    username = str(getattr(user, "username", None) or "unknown")
    code = _error_code(error)
    # 列表工具失败时返回单项错误；正常日志行也可能包含 error 字段。
    if isinstance(result, list) and len(result) == 1 and isinstance(result[0], dict) and set(result[0]) == {"error"}:
        result = result[0]
    if isinstance(result, dict) and result.get("error"):
        code = 403 if result.get("error_code") == 403 else 500
    # 参数、结果及异常都可能含模型生成的自由文本，审计只保存状态。
    outcome = {200: "success", 403: "denied", 499: "cancelled", 500: "failed"}[code]

    try:
        async with async_db_session() as session, session.begin():
            session.add(
                OperationLogModel(
                    username=username,
                    request_path=f"/ai/tool/{tool_name}",
                    request_method="AI",
                    request_payload="{}",
                    response_code=code,
                    response_json=json.dumps({"status": outcome}),
                    process_time=f"{elapsed:.2f}s",
                    description=(
                        f"AI 工具调用（{'已确认' if confirmed else '自动'}）：{tool_name}"
                        + (f" | session={session_id}" if session_id else "")
                    )[:255],
                    request_ip="ai",
                )
            )
    except Exception:
        logger.exception("AI 工具审计写入失败: tool={} user={}", tool_name, username)


def audit_tool(
    spec: Any, auth: AuthSchema, session_id: str | None = None
) -> Callable[..., Awaitable[Any]]:
    """包装工具函数，保持原签名（Agno 仍按原参数调用）。"""

    @wraps(spec.func)
    async def wrapped(*args: Any, **kwargs: Any) -> Any:
        started = time.perf_counter()
        try:
            result = await spec.func(*args, **kwargs)
        except (Exception, asyncio.CancelledError) as exc:
            await write_tool_audit(
                auth,
                tool_name=spec.name,
                arguments={"args": args, "kwargs": kwargs},
                result=None,
                elapsed=time.perf_counter() - started,
                error=type(exc).__name__,
                session_id=session_id,
            )
            raise
        await write_tool_audit(
            auth,
            tool_name=spec.name,
            arguments={"args": args, "kwargs": kwargs},
            result=result,
            elapsed=time.perf_counter() - started,
            error=None,
            session_id=session_id,
        )
        return result

    return wrapped


async def write_approval_audit(
    auth: AuthSchema,
    action: str,
    tool_name: str,
    arguments: dict[str, Any],
    run_id: str,
    error: str | None = None,
) -> None:
    """记录审批生命周期：requested / approved / rejected / expired。"""
    from app.modules.system.log.model import OperationLogModel

    try:
        async with async_db_session() as session, session.begin():
            session.add(
                OperationLogModel(
                    username=str(getattr(getattr(auth, "user", None), "username", None) or "unknown"),
                    request_path=f"/ai/approval/{action}",
                    request_method="AI",
                    request_payload="{}",
                    response_code=410 if action == "expired" else _error_code(error),
                    response_json=json.dumps({"run_id": run_id, "status": action}),
                    process_time="0s",
                    description=f"AI 工具审批 {action}: {tool_name} | run={run_id}"[:255],
                    request_ip="ai",
                )
            )
    except Exception:
        logger.exception("AI 审批审计写入失败: action={} tool={}", action, tool_name)
