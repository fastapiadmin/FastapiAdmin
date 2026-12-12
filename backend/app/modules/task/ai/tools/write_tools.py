"""AI 写工具：只提供待确认的执行定义，不直接注入 Agno。"""

from __future__ import annotations

import json
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from agno.tools.function import Function
from pydantic import BaseModel, Field

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.modules.system.ticket.schema import (
    TicketCommentCreateSchema,
    TicketCreateSchema,
    TicketUpdateSchema,
)
from app.modules.system.ticket.service import TicketCommentService, TicketService
from app.modules.task.cronjob.job.service import JobService

from .audit import write_tool_audit

_CONFIRM_KEY = "ai:tool-confirm:"
_CONFIRM_TTL = 300


@dataclass(frozen=True)
class WriteToolSpec:
    name: str
    description: str
    permission: str
    risk: str
    input_schema: type
    handler: Callable[[AuthSchema, dict[str, Any]], Awaitable[Any]]


class SchedulerJobControlSchema(BaseModel):
    """AI 控制单个定时任务的参数。"""

    job_id: str = Field(..., min_length=1, max_length=64, description="调度器任务 ID")


class TicketCommentInputSchema(BaseModel):
    """AI 添加工单评论的参数。"""

    ticket_id: int = Field(..., ge=1, description="工单 ID")
    content: str = Field(..., min_length=1, max_length=2000, description="评论内容")


class TicketStatusUpdateSchema(BaseModel):
    """AI 更新工单状态的参数。"""

    ticket_id: int = Field(..., ge=1, description="工单 ID")
    status: int = Field(..., ge=0, le=3, description="0 待处理 / 1 处理中 / 2 已完成 / 3 已关闭")


async def _create_ticket(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    data = TicketCreateSchema(**arguments)
    async with async_db_session() as db, db.begin():
        ticket = await TicketService(auth, db).create(data)
    return ticket.model_dump(mode="json")


async def _pause_job(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    params = SchedulerJobControlSchema(**arguments)
    JobService.pause_job(job_id=params.job_id)
    return {"job_id": params.job_id, "action": "pause", "status": "paused"}


async def _resume_job(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    params = SchedulerJobControlSchema(**arguments)
    JobService.resume_job(job_id=params.job_id)
    return {"job_id": params.job_id, "action": "resume", "status": "running"}


async def _add_ticket_comment(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    params = TicketCommentInputSchema(**arguments)
    async with async_db_session() as db, db.begin():
        comment = await TicketCommentService(auth, db).create(
            params.ticket_id, TicketCommentCreateSchema(content=params.content)
        )
    return comment.model_dump(mode="json")


async def _update_ticket_status(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    params = TicketStatusUpdateSchema(**arguments)
    async with async_db_session() as db, db.begin():
        ticket = await TicketService(auth, db).update(
            params.ticket_id, TicketUpdateSchema(status=params.status)
        )
    return ticket.model_dump(mode="json")


WRITE_TOOLS: dict[str, WriteToolSpec] = {
    "create_ticket": WriteToolSpec(
        name="create_ticket",
        description="创建一个工单，需要用户确认后才会执行",
        permission="module_task:ai:chat:create",
        risk="write",
        input_schema=TicketCreateSchema,
        handler=_create_ticket,
    ),
    "pause_scheduled_job": WriteToolSpec(
        name="pause_scheduled_job",
        description="暂停一个定时任务，需要用户确认后才会执行",
        permission="module_task:cronjob:job:task",
        risk="dangerous",
        input_schema=SchedulerJobControlSchema,
        handler=_pause_job,
    ),
    "resume_scheduled_job": WriteToolSpec(
        name="resume_scheduled_job",
        description="恢复一个定时任务，需要用户确认后才会执行",
        permission="module_task:cronjob:job:task",
        risk="dangerous",
        input_schema=SchedulerJobControlSchema,
        handler=_resume_job,
    ),
    "add_ticket_comment": WriteToolSpec(
        name="add_ticket_comment",
        description="给工单添加一条评论，需要用户确认后才会执行",
        permission="module_task:ai:chat:create",
        risk="write",
        input_schema=TicketCommentInputSchema,
        handler=_add_ticket_comment,
    ),
    "update_ticket_status": WriteToolSpec(
        name="update_ticket_status",
        description="更新工单状态，需要用户确认后才会执行",
        permission="module_task:ai:chat:create",
        risk="write",
        input_schema=TicketStatusUpdateSchema,
        handler=_update_ticket_status,
    ),
}


def _check_permission(auth: AuthSchema, permission: str) -> bool:
    user = getattr(auth, "user", None)
    if getattr(user, "is_superuser", False):
        return True
    return permission in (getattr(auth, "permissions", None) or [])


async def save_paused_approval(
    redis: Any,
    auth: AuthSchema,
    run_id: str | None,
    session_id: str | None,
    requirements: list[Any],
) -> bool:
    """保存 Agno 原生暂停 run 的产品索引，不保存执行状态。"""
    if not run_id or not requirements or not hasattr(redis, "set"):
        return False
    first = requirements[0]
    tool = getattr(first, "tool_execution", None)
    payload = {
        "native": True,
        "user_id": str(auth.user.id) if auth.user else "",
        "run_id": run_id,
        "session_id": session_id,
        "requirements": [item.to_dict() for item in requirements],
        "tool_name": getattr(tool, "tool_name", "tool"),
        "arguments": getattr(tool, "tool_args", {}) or {},
    }
    await redis.set(f"{_CONFIRM_KEY}{run_id}", json.dumps(payload, ensure_ascii=False), ex=_CONFIRM_TTL)
    return True


async def _confirm_native(auth: AuthSchema, redis: Any, confirmation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    from agno.run.requirement import RunRequirement

    from app.modules.task.ai.chat.crud import TEAM_ID, ChatSessionCRUD
    from app.modules.task.ai.chat.service import AgnoFactory

    session_id = str(payload.get("session_id") or "")
    run_id = str(payload.get("run_id") or "")
    requirements = [RunRequirement.from_dict(item) for item in payload.get("requirements") or []]
    for requirement in requirements:
        requirement.confirm()
    crud = ChatSessionCRUD(auth)
    team = AgnoFactory().create_agent(
        user_id=auth.user.username or "user",
        team_id=TEAM_ID,
        session_id=session_id,
        db=crud.db,
        tools=build_native_tools(auth, session_id=session_id),
    )
    result = await team.acontinue_run(
        run_id=run_id,
        session_id=session_id,
        requirements=requirements,
    )
    await redis.delete(f"{_CONFIRM_KEY}{confirmation_id}")
    return {
        "tool_name": payload.get("tool_name"),
        "status": "success",
        "result": str(getattr(result, "content", "") or ""),
    }


async def confirm_tool(auth: AuthSchema, redis: Any, confirmation_id: str) -> dict[str, Any]:
    key = f"{_CONFIRM_KEY}{confirmation_id}"
    raw = await redis.get(key)
    if not raw:
        raise ValueError("确认已过期，请重新发起")
    payload = json.loads(raw)
    if payload.get("user_id") != str(auth.user.id):
        raise PermissionError("确认不属于当前用户")
    if payload.get("native"):
        return await _confirm_native(auth, redis, confirmation_id, payload)
    raise ValueError("旧确认已失效，请重新发起")


def build_native_tools(auth: AuthSchema, session_id: str | None = None) -> list[Any]:
    """把真实写工具暴露给 Agno，由 Function.requires_confirmation 暂停。"""
    tools: list[Function] = []
    for spec in WRITE_TOOLS.values():
        if not _check_permission(auth, spec.permission):
            continue

        async def entrypoint(_spec=spec, **kwargs: Any) -> Any:
            data = _spec.input_schema(**kwargs).model_dump(mode="json")
            started = time.perf_counter()
            try:
                result = await _spec.handler(auth, data)
            except Exception as exc:
                await write_tool_audit(
                    auth,
                    tool_name=_spec.name,
                    arguments=data,
                    result=None,
                    elapsed=time.perf_counter() - started,
                    error=f"{type(exc).__name__}: {exc}"[:300],
                    confirmed=True,
                    session_id=session_id,
                )
                raise
            await write_tool_audit(
                auth,
                tool_name=_spec.name,
                arguments=data,
                result=result,
                elapsed=time.perf_counter() - started,
                confirmed=True,
                session_id=session_id,
            )
            return result

        tools.append(
            Function(
                name=spec.name,
                description=spec.description,
                parameters=spec.input_schema.model_json_schema(),
                entrypoint=entrypoint,
                requires_confirmation=True,
                stop_after_tool_call=False,
            )
        )
    return tools


async def list_pending_tools(auth: AuthSchema, redis: Any) -> list[dict[str, Any]]:
    """列出当前用户待确认的写操作（不清除令牌）。"""
    if not hasattr(redis, "scan_iter"):
        return []
    user_id = str(auth.user.id) if auth.user else ""
    pending: list[dict[str, Any]] = []
    async for key in redis.scan_iter(match=f"{_CONFIRM_KEY}*", count=50):
        raw = await redis.get(key)
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if str(payload.get("user_id")) != user_id:
            continue
        if payload.get("native"):
            pending.append({
                "confirmation_id": str(key).split(":")[-1],
                "tool_name": payload.get("tool_name"),
                "summary": f"Agno 待确认：{payload.get('tool_name')}",
                "arguments": payload.get("arguments") or {},
            })
    return pending
