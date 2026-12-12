"""AI 写工具：只提供待确认的执行定义，不直接注入 Agno。"""

from __future__ import annotations

import json
import time
import uuid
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


def _summary(spec: WriteToolSpec, arguments: dict[str, Any]) -> str:
    if spec.name in {"pause_scheduled_job", "resume_scheduled_job"}:
        action = "暂停" if spec.name.startswith("pause") else "恢复"
        return f"将{action}定时任务 {arguments.get('job_id')}"
    if spec.name == "add_ticket_comment":
        content = str(arguments.get("content") or "")
        preview = content[:30] + ("…" if len(content) > 30 else "")
        return f"将给工单 #{arguments.get('ticket_id')} 添加评论「{preview}」"
    if spec.name == "update_ticket_status":
        labels = {0: "待处理", 1: "处理中", 2: "已完成", 3: "已关闭"}
        return f"将工单 #{arguments.get('ticket_id')} 状态改为「{labels.get(arguments.get('status'), '未知')}」"
    title = arguments.get("title") or "未命名工单"
    return f"将创建工单「{title}」"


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


async def propose_tool(
    auth: AuthSchema,
    redis: Any,
    tool_name: str,
    arguments: dict[str, Any],
    session_id: str | None = None,
) -> dict[str, Any]:
    spec = WRITE_TOOLS.get(tool_name)
    if not spec:
        raise ValueError("不支持的工具")
    if not _check_permission(auth, spec.permission):
        raise PermissionError("没有执行该工具的权限")
    data = spec.input_schema(**arguments).model_dump(mode="json")
    user_id = str(auth.user.id) if auth.user else ""
    confirmation_id = uuid.uuid4().hex
    payload = {
        "user_id": user_id,
        "tool_name": tool_name,
        "arguments": data,
        "session_id": session_id,
        "created_at": time.time(),
    }
    await redis.set(f"{_CONFIRM_KEY}{confirmation_id}", json.dumps(payload, ensure_ascii=False), ex=_CONFIRM_TTL)
    return {
        "confirmation_id": confirmation_id,
        "tool_name": tool_name,
        "risk": spec.risk,
        "requires_confirmation": True,
        "summary": _summary(spec, data),
        "expires_in": _CONFIRM_TTL,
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
    spec = WRITE_TOOLS.get(payload.get("tool_name"))
    if not spec:
        raise ValueError("工具已不可用")
    await redis.delete(key)
    started = time.perf_counter()
    try:
        result = await spec.handler(auth, payload.get("arguments") or {})
    except Exception as exc:
        await write_tool_audit(
            auth,
            tool_name=spec.name,
            arguments=payload.get("arguments") or {},
            result=None,
            elapsed=time.perf_counter() - started,
            error=f"{type(exc).__name__}: {exc}"[:300],
            confirmed=True,
            session_id=payload.get("session_id"),
        )
        raise
    await write_tool_audit(
        auth,
        tool_name=spec.name,
        arguments=payload.get("arguments") or {},
        result=result,
        elapsed=time.perf_counter() - started,
        confirmed=True,
        session_id=payload.get("session_id"),
    )
    return {"tool_name": spec.name, "status": "success", "result": result}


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


def build_proposal_tools(
    auth: AuthSchema, redis: Any, session_id: str | None = None
) -> list[Any]:
    """向模型暴露“发起确认”工具，不暴露真正执行函数。"""
    from .registry import ReadonlyToolSpec

    if not _check_permission(auth, "module_task:ai:chat:create"):
        return []

    async def propose_create_ticket(
        title: str,
        ticket_type: str = "suggestion",
        summary: str | None = None,
    ) -> dict[str, Any]:
        """发起创建工单的确认请求，不直接创建工单。"""
        try:
            return await propose_tool(
                auth,
                redis,
                "create_ticket",
                {"title": title, "ticket_type": ticket_type, "summary": summary},
                session_id=session_id,
            )
        except Exception as exc:
            return {"error": f"发起确认失败: {type(exc).__name__}: {exc}"[:300]}

    async def propose_pause_scheduled_job(job_id: str) -> dict[str, Any]:
        """发起暂停定时任务的确认请求，不直接暂停。"""
        try:
            return await propose_tool(
                auth, redis, "pause_scheduled_job", {"job_id": job_id}, session_id=session_id
            )
        except Exception as exc:
            return {"error": f"发起确认失败: {type(exc).__name__}: {exc}"[:300]}

    async def propose_resume_scheduled_job(job_id: str) -> dict[str, Any]:
        """发起恢复定时任务的确认请求，不直接恢复。"""
        try:
            return await propose_tool(
                auth, redis, "resume_scheduled_job", {"job_id": job_id}, session_id=session_id
            )
        except Exception as exc:
            return {"error": f"发起确认失败: {type(exc).__name__}: {exc}"[:300]}

    async def propose_add_ticket_comment(ticket_id: int, content: str) -> dict[str, Any]:
        """发起添加工单评论的确认请求，不直接写入评论。"""
        try:
            return await propose_tool(
                auth,
                redis,
                "add_ticket_comment",
                {"ticket_id": ticket_id, "content": content},
                session_id=session_id,
            )
        except Exception as exc:
            return {"error": f"发起确认失败: {type(exc).__name__}: {exc}"[:300]}

    async def propose_update_ticket_status(ticket_id: int, status: int) -> dict[str, Any]:
        """发起更新工单状态的确认请求，不直接修改工单。"""
        try:
            return await propose_tool(
                auth,
                redis,
                "update_ticket_status",
                {"ticket_id": ticket_id, "status": status},
                session_id=session_id,
            )
        except Exception as exc:
            return {"error": f"发起确认失败: {type(exc).__name__}: {exc}"[:300]}

    proposals: list[Any] = []
    if _check_permission(auth, WRITE_TOOLS["pause_scheduled_job"].permission):
        proposals.extend(
            [
                ReadonlyToolSpec(
                    "propose_pause_scheduled_job",
                    "发起暂停定时任务的确认请求；用户确认后才会真正暂停",
                    propose_pause_scheduled_job,
                    permission="module_task:cronjob:job:task",
                    risk="dangerous",
                    requires_confirmation=True,
                ),
                ReadonlyToolSpec(
                    "propose_resume_scheduled_job",
                    "发起恢复定时任务的确认请求；用户确认后才会真正恢复",
                    propose_resume_scheduled_job,
                    permission="module_task:cronjob:job:task",
                    risk="dangerous",
                    requires_confirmation=True,
                ),
            ]
        )
    proposals.extend(
        [
            ReadonlyToolSpec(
                "propose_add_ticket_comment",
                "发起给工单添加评论的确认请求；用户确认后才会真正写入",
                propose_add_ticket_comment,
                permission="module_task:ai:chat:create",
                risk="write",
                requires_confirmation=True,
            ),
            ReadonlyToolSpec(
                "propose_update_ticket_status",
                "发起更新工单状态的确认请求；用户确认后才会真正修改",
                propose_update_ticket_status,
                permission="module_task:ai:chat:create",
                risk="write",
                requires_confirmation=True,
            ),
            ReadonlyToolSpec(
                "propose_create_ticket",
                "发起创建工单的确认请求；用户确认后才会真正创建",
                propose_create_ticket,
                permission="module_task:ai:chat:create",
                risk="write",
                requires_confirmation=True,
            ),
        ]
    )
    return proposals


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
            continue
        spec = WRITE_TOOLS.get(payload.get("tool_name"))
        pending.append({
            "confirmation_id": str(key).split(":")[-1],
            "tool_name": payload.get("tool_name"),
            "summary": _summary(spec, payload.get("arguments") or {}) if spec else "",
            "arguments": payload.get("arguments") or {},
        })
    return pending
