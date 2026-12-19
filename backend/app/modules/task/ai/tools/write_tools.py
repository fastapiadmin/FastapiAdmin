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
    model_config: dict[str, Any] | None = None,
) -> bool:
    """持久化 Agno 暂停 run 的产品索引；Agno 仍是状态源。"""
    if not run_id or not requirements:
        return False
    from datetime import UTC, datetime, timedelta

    from app.core.database import async_db_session
    from app.modules.task.ai.chat.approval_model import AiToolApprovalModel
    from app.modules.task.ai.tools.audit import write_approval_audit

    first = requirements[0]
    tool = getattr(first, "tool_execution", None)
    tool_name = str(getattr(tool, "tool_name", "tool") or "tool")
    arguments = getattr(tool, "tool_args", {}) or {}
    payload = json.loads(json.dumps([item.to_dict() for item in requirements], ensure_ascii=False, default=str))
    async with async_db_session() as db, db.begin():
        db.add(
            AiToolApprovalModel(
                user_id=int(auth.user.id),
                agno_run_id=run_id,
                session_id=session_id,
                tool_name=tool_name,
                arguments=arguments,
                requirements=payload,
                model_config=model_config,
                summary=f"Agno 待确认：{tool_name}",
                status="pending",
                expires_at=datetime.now(UTC) + timedelta(seconds=_CONFIRM_TTL),
            )
        )
    await write_approval_audit(auth, "requested", tool_name, arguments, run_id)
    return True


async def _confirm_native(auth: AuthSchema, redis: Any, confirmation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    from agno.run.requirement import RunRequirement

    from app.modules.task.ai.chat.crud import TEAM_ID, ChatSessionCRUD
    from app.modules.task.ai.chat.service import AgnoFactory, ChatService

    session_id = str(payload.get("session_id") or "")
    run_id = str(payload.get("run_id") or "")
    requirements = [RunRequirement.from_dict(item) for item in payload.get("requirements") or []]
    for requirement in requirements:
        requirement.confirm()
    crud = ChatSessionCRUD(auth)
    chat = ChatService(auth, redis)
    extensions: dict[str, Any] = {"skills": None, "mcp_tools": [], "mcp_toolkits": [], "tool_hooks": []}
    try:
        # 确认后的继续运行也要带齐同一批工具：MCP 工具由 Agno 按函数名查表，
        # 只放内置写工具会让已确认的 MCP 调用被当成未知工具拒绝。
        mode, agent_config, extensions = await chat._prepare_chat(
            crud,
            session_id,
            mode=None,
            agent_code=None,
            skill_codes=None,
            mcp_server_codes=None,
            use_tools=True,
        )
        allowed_tools = set(agent_config.get("tool_keys") or []) if agent_config else None
        tools = chat._chat_tools(True, session_id=session_id, allowed_tools=allowed_tools)
        team = AgnoFactory().create_agent(
            user_id=auth.user.username or "user",
            team_id=TEAM_ID,
            session_id=session_id,
            db=crud.db,
            model_config=payload.get("model_config"),
            tools=tools,
            agent_tools=[*tools, *extensions["mcp_tools"]],
            agent_skills=extensions["skills"],
            agent_tool_hooks=extensions["tool_hooks"] or None,
            mode=mode,
            agent_config=agent_config,
        )
        result = await team.acontinue_run(
            run_id=run_id,
            session_id=session_id,
            requirements=requirements,
        )
    finally:
        await chat._close_mcp_toolkits(extensions["mcp_toolkits"])
    await redis.delete(f"{_CONFIRM_KEY}{confirmation_id}")
    return {
        "tool_name": payload.get("tool_name"),
        "status": "success",
        "result": str(getattr(result, "content", "") or ""),
    }


async def confirm_tool(auth: AuthSchema, redis: Any, confirmation_id: str) -> dict[str, Any]:
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.core.database import async_db_session
    from app.modules.task.ai.chat.approval_model import AiToolApprovalModel
    from app.modules.task.ai.tools.audit import write_approval_audit

    async with async_db_session() as db, db.begin():
        row = (
            await db.execute(
                select(AiToolApprovalModel).where(
                    AiToolApprovalModel.agno_run_id == confirmation_id,
                    AiToolApprovalModel.user_id == auth.user.id,
                    AiToolApprovalModel.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if row is None:
            raise ValueError("确认已过期或不属于当前用户")
        if row.status != "pending" or row.expires_at <= datetime.now(UTC):
            row.status = "expired"
            row.resolved_at = datetime.now(UTC)
            await write_approval_audit(auth, "expired", row.tool_name, row.arguments or {}, confirmation_id)
            raise ValueError("确认已过期，请重新发起")
        spec = WRITE_TOOLS.get(row.tool_name)
        # 内置写工具按 WRITE_TOOLS 的权限校验；MCP 工具没有内建规格，由续跑时
        # 按当前会话能力的重新鉴权（_prepare_chat → _permitted_mcp_tools）兜底。
        is_mcp_tool = str(row.tool_name or "").startswith("mcp_")
        if (spec is None and not is_mcp_tool) or (spec is not None and not _check_permission(auth, spec.permission)):
            row.status = "rejected"
            row.resolved_at = datetime.now(UTC)
            await write_approval_audit(
                auth, "rejected", row.tool_name, row.arguments or {}, confirmation_id, "permission denied"
            )
            raise PermissionError("没有执行该工具的权限")
        payload = {
            "native": True,
            "user_id": str(auth.user.id),
            "run_id": row.agno_run_id,
            "session_id": row.session_id,
            "requirements": row.requirements or [],
            "model_config": row.model_config,
            "tool_name": row.tool_name,
            "arguments": row.arguments or {},
        }
        try:
            result = await _confirm_native(auth, redis, confirmation_id, payload)
        except Exception as exc:
            row.status = "rejected"
            row.resolved_at = datetime.now(UTC)
            await write_approval_audit(
                auth, "rejected", row.tool_name, row.arguments or {}, confirmation_id, str(exc)[:300]
            )
            raise
        row.status = "approved"
        row.resolved_at = datetime.now(UTC)
        await write_approval_audit(auth, "approved", row.tool_name, row.arguments or {}, confirmation_id)
        return result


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


async def list_pending_tools(auth: AuthSchema, redis: Any = None) -> list[dict[str, Any]]:
    """列出当前用户未过期的 Agno 暂停审批。"""
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.core.database import async_db_session
    from app.modules.task.ai.chat.approval_model import AiToolApprovalModel

    async with async_db_session() as db:
        rows = (
            await db.execute(
                select(AiToolApprovalModel)
                .where(
                    AiToolApprovalModel.user_id == auth.user.id,
                    AiToolApprovalModel.status == "pending",
                    AiToolApprovalModel.expires_at > datetime.now(UTC),
                    AiToolApprovalModel.is_deleted.is_(False),
                )
                .order_by(AiToolApprovalModel.created_time.desc())
                .limit(50)
            )
        ).scalars().all()
    return [
        {
            "confirmation_id": row.agno_run_id,
            "tool_name": row.tool_name,
            "summary": row.summary or f"Agno 待确认：{row.tool_name}",
            "arguments": row.arguments or {},
        }
        for row in rows
    ]
