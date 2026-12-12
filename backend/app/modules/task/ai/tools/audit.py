"""AI 工具调用审计：复用现有操作日志表，记录谁通过 AI 调用了什么工具。"""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from functools import wraps
from typing import Any

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.core.logger import logger

_SENSITIVE_KEYS = {"api_key", "apikey", "password", "token", "access_token", "refresh_token", "secret"}


def _redact(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: ("******" if str(key).lower() in _SENSITIVE_KEYS else _redact(item))
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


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
    payload = json.dumps(_redact(arguments), ensure_ascii=False)
    response = json.dumps(_redact(result), ensure_ascii=False, default=str)
    if len(payload) > 2000:
        payload = "请求参数过长"
    if len(response) > 2000:
        response = "响应内容过长"

    try:
        async with async_db_session() as session, session.begin():
            session.add(
                OperationLogModel(
                    username=username,
                    request_path=f"/ai/tool/{tool_name}",
                    request_method="AI",
                    request_payload=payload,
                    response_code=500 if error else 200,
                    response_json=json.dumps({"error": error} if error else {"result": response}, ensure_ascii=False),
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
        except Exception as exc:
            await write_tool_audit(
                auth,
                tool_name=spec.name,
                arguments={"args": args, "kwargs": kwargs},
                result=None,
                elapsed=time.perf_counter() - started,
                error=f"{type(exc).__name__}: {exc}"[:300],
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
                    request_payload=json.dumps(_redact(arguments), ensure_ascii=False)[:2000],
                    response_code=500 if error else 200,
                    response_json=json.dumps({"run_id": run_id, "error": error}, ensure_ascii=False),
                    process_time="0s",
                    description=f"AI 工具审批 {action}: {tool_name} | run={run_id}"[:255],
                    request_ip="ai",
                )
            )
    except Exception:
        logger.exception("AI 审批审计写入失败: action={} tool={}", action, tool_name)
