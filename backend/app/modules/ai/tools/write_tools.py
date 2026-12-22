"""AI 写工具：只提供待确认的执行定义，不直接注入 Agno。"""

from __future__ import annotations

import asyncio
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
from app.modules.task.cronjob.node.service import NodeService

from .audit import write_tool_audit
from .registry import check_agent_tool, current_tool_auth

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

    job_id: str = Field(..., min_length=1, max_length=64, description="调度器任务 ID（node-<节点ID>）")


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


def _node_id_from_job_id(job_id: str) -> int:
    """把调度器任务 ID（node-<id>）还原为节点主键。"""
    prefix, _, raw_id = job_id.strip().partition("-")
    if prefix != "node" or not raw_id.isdigit():
        raise ValueError("仅支持 node-<节点ID> 形式的定时任务")
    return int(raw_id)


async def _set_job_status(auth: AuthSchema, arguments: dict[str, Any], status: int) -> dict[str, Any]:
    params = SchedulerJobControlSchema(**arguments)
    node_id = _node_id_from_job_id(params.job_id)
    async with async_db_session() as db, db.begin():
        service = NodeService(auth, db)
        await service.detail(node_id)
        await service.batch_set_status([node_id], status)
    return {
        "job_id": params.job_id,
        "action": "pause" if status == 1 else "resume",
        "status": "paused" if status == 1 else "running",
    }


async def _pause_job(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    return await _set_job_status(auth, arguments, 1)


async def _resume_job(auth: AuthSchema, arguments: dict[str, Any]) -> dict[str, Any]:
    return await _set_job_status(auth, arguments, 0)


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
    from app.modules.ai.chat.approval_model import AiToolApprovalModel
    from app.modules.ai.tools.audit import write_approval_audit

    first = requirements[0]
    tool = getattr(first, "tool_execution", None)
    tool_name = str(getattr(tool, "tool_name", "tool") or "tool")
    arguments = getattr(tool, "tool_args", {}) or {}
    payload = json.loads(json.dumps([item.to_dict() for item in requirements], ensure_ascii=False, default=str))
    async with async_db_session() as db, db.begin():
        from app.modules.ai.chat.hitl_ticket import create_hitl_ticket

        row = AiToolApprovalModel(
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
        db.add(row)
        await db.flush()
        # 桥接系统工单：暂停时生成一张「AI 待确认」工单，确认/拒绝后回写状态。
        row.ticket_id = await create_hitl_ticket(
            auth,
            db,
            kind="tool",
            run_id=run_id,
            title=f"【AI 待确认】{tool_name}",
            summary=f"AI 写操作待确认：{tool_name}",
            content=_approval_ticket_content(tool_name, arguments, session_id, run_id),
        )
    await write_approval_audit(auth, "requested", tool_name, arguments, run_id)
    return True


def _approval_ticket_content(
    tool_name: str, arguments: dict[str, Any], session_id: str | None, run_id: str
) -> str:
    try:
        args = json.dumps(arguments, ensure_ascii=False, indent=2, default=str)[:2000]
    except (TypeError, ValueError):
        args = str(arguments)[:2000]
    return "\n".join(
        [
            "来源：AI 智能助手（Agno 待确认）",
            f"操作：{tool_name}",
            f"会话：{session_id or '-'}",
            f"运行：{run_id}",
            "参数：",
            args,
            "",
            "处理方式：在这张工单里点「确认执行 / 拒绝」，或在 AI 助手「待确认操作」中确认。",
        ]
    )


def _check_continuation(result: Any, expected: set[tuple[str, str]]) -> None:
    """Agno 可能以正常返回值表示失败，或由成员消化工具异常后继续生成。"""
    from agno.run.base import RunStatus

    status = getattr(result, "status", None)
    if status == RunStatus.paused:
        raise ValueError("运行再次暂停，请核实执行情况")
    if status != RunStatus.completed:
        raise ValueError("运行未完成，请核实执行情况")
    completed = set()
    runs = [result]
    while runs:
        run = runs.pop()
        runs.extend(getattr(run, "member_responses", None) or [])
        for tool in getattr(run, "tools", None) or []:
            key = (tool.tool_call_id, tool.tool_name)
            if key not in expected:
                continue
            if run.status != RunStatus.completed or getattr(tool, "tool_call_error", False) or getattr(tool, "confirmed", None) is False:
                raise ValueError("工具执行未完成，请核实执行情况")
            if getattr(tool, "result", None) is not None:
                completed.add(key)
    if completed != expected:
        raise ValueError("无法确认工具执行结果，请核实执行情况")


async def _confirm_native(auth: AuthSchema, redis: Any, confirmation_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    from agno.run.requirement import RunRequirement

    from app.modules.ai.chat.crud import TEAM_ID, ChatSessionCRUD
    from app.modules.ai.chat.service import AgnoFactory, ChatService

    session_id = str(payload.get("session_id") or "")
    run_id = str(payload.get("run_id") or "")
    raw = payload.get("requirements") or []
    names = [(item.get("tool_execution") or {}).get("tool_name") for item in raw]
    if not names or names[0] != payload.get("tool_name"):
        raise PermissionError("待确认操作不匹配")
    for name in names:
        if not isinstance(name, str) or not name:
            raise PermissionError("待确认操作无效")
        if not name.startswith("mcp_"):
            spec = WRITE_TOOLS.get(name)
            if not spec or not _check_permission(auth, spec.permission):
                raise PermissionError("没有执行该工具的权限")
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
        tools = chat._chat_tools(True, session_id=session_id, allowed_tools=allowed_tools, agent_code=(agent_config or {}).get("code"))
        for name in names:
            if name.startswith("mcp_"):
                kits = [kit for kit in extensions["mcp_toolkits"] if name.startswith(kit.tool_name_prefix + "_")]
                if len(kits) != 1:
                    raise PermissionError("MCP 工具不可用")
                kit = kits[0]
                original = name.removeprefix(kit.tool_name_prefix + "_")
                if kit.include_tools is not None and original not in kit.include_tools:
                    raise PermissionError("MCP 工具未授权")
                if not kit.functions:
                    await kit.connect()
                if name not in kit.functions:
                    raise PermissionError("MCP 工具不可用")
            elif allowed_tools is not None and name not in allowed_tools:
                raise PermissionError("智能体未授权该工具")
        expected = {(item["tool_execution"].get("tool_call_id"), name) for item, name in zip(raw, names, strict=True)}
        if len(expected) != len(raw) or not all(call_id for call_id, _ in expected):
            raise PermissionError("待确认操作标识无效")
        requirements = [RunRequirement.from_dict(item) for item in raw]
        for requirement in requirements:
            requirement.confirm()
        team = AgnoFactory().create_agent(
            user_id=auth.user.username or "user",
            team_id=TEAM_ID,
            session_id=session_id,
            db=crud.db,
            model_config=payload.get("model_config"),
            chat_retry=False,
            tools=tools,
            agent_tools=[*tools, *extensions["mcp_tools"]],
            agent_skills=extensions["skills"],
            agent_tool_hooks=extensions["tool_hooks"] or None,
            mode=mode,
            agent_config=agent_config,
            enable_memory=extensions.get("enable_memory"),
        )
        result = await team.acontinue_run(
            run_id=run_id,
            session_id=session_id,
            requirements=requirements,
        )
        _check_continuation(result, expected)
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
    from app.modules.ai.chat.approval_model import AiToolApprovalModel
    from app.modules.ai.chat.hitl_ticket import close_hitl_ticket
    from app.modules.ai.tools.audit import write_approval_audit

    error = None
    async with async_db_session() as db, db.begin():
        row = (await db.execute(select(AiToolApprovalModel).where(
            AiToolApprovalModel.agno_run_id == confirmation_id,
            AiToolApprovalModel.is_deleted.is_(False),
        ).with_for_update())).scalar_one_or_none()
        if row is None or (row.user_id != auth.user.id and not auth.user.is_superuser):
            raise ValueError("确认已过期或不属于当前用户")
        if row.status != "pending":
            raise ValueError("确认已处理或已过期")
        tool_name = row.tool_name
        expires = row.expires_at
        if expires.tzinfo is None:  # SQLite/MySQL 返回无时区的 UTC 值
            expires = expires.replace(tzinfo=UTC)
        if expires <= datetime.now(UTC):
            status = "expired"
            reply = "确认已过期，请重新发起"
            error = ValueError(reply)
        else:
            try:
                owner = await current_tool_auth(row.user_id, "module_task:ai:chat:query")
                if tool_name not in WRITE_TOOLS and not tool_name.startswith("mcp_"):
                    raise PermissionError("未知工具")
                result = await _confirm_native(owner, redis, confirmation_id, {
                    "user_id": str(row.user_id), "run_id": row.agno_run_id,
                    "session_id": row.session_id, "requirements": row.requirements,
                    "model_config": row.model_config, "tool_name": tool_name,
                })
            except (Exception, asyncio.CancelledError) as exc:
                status = "rejected"
                reply = "操作未完成，请核实执行情况"
                error = ValueError(reply)
                if isinstance(exc, PermissionError):
                    reply = "无执行权限，已拒绝该 AI 操作"
                    error = PermissionError(reply)
                elif isinstance(exc, asyncio.CancelledError):
                    error = exc
            else:
                status = "approved"
                reply = "已在 AI 助手确认并执行该操作"
        row.status = status
        row.resolved_at = datetime.now(UTC)
        await close_hitl_ticket(auth, db, getattr(row, "ticket_id", None), approved=status == "approved", reply=reply)
    # 离开事务后再抛错，避免撤权拒绝及工单关闭随异常回滚。
    await write_approval_audit(auth, status, tool_name, {}, confirmation_id, type(error).__name__ if error else None)
    if error is not None:
        raise error
    return result


async def reject_tool(auth: AuthSchema, redis: Any, confirmation_id: str) -> dict[str, Any]:
    """明确拒绝一个待确认的 AI 写操作（不执行工具）。"""
    from datetime import UTC, datetime

    from sqlalchemy import select

    from app.core.database import async_db_session
    from app.modules.ai.chat.approval_model import AiToolApprovalModel
    from app.modules.ai.chat.hitl_ticket import close_hitl_ticket
    from app.modules.ai.tools.audit import write_approval_audit

    async with async_db_session() as db, db.begin():
        row = (
            await db.execute(
                select(AiToolApprovalModel).where(
                    AiToolApprovalModel.agno_run_id == confirmation_id,
                    AiToolApprovalModel.is_deleted.is_(False),
                ).with_for_update()
            )
        ).scalar_one_or_none()
        if row is None or (row.user_id != auth.user.id and not auth.user.is_superuser):
            raise ValueError("确认已过期或不属于当前用户")
        if row.status != "pending":
            raise ValueError("确认已处理或已过期")
        row.status = "rejected"
        row.resolved_at = datetime.now(UTC)
        await write_approval_audit(
            auth, "rejected", row.tool_name, row.arguments or {}, confirmation_id, "PermissionError"
        )
        await close_hitl_ticket(auth, db, getattr(row, "ticket_id", None), approved=False, reply="用户已拒绝该 AI 操作")
        tool_name = row.tool_name
    if redis is not None:
        await redis.delete(f"{_CONFIRM_KEY}{confirmation_id}")
    return {"tool_name": tool_name, "status": "rejected"}


def build_native_tools(auth: AuthSchema, session_id: str | None = None, *, agent_code: str | None = None) -> list[Any]:
    """把真实写工具暴露给 Agno，由 Function.requires_confirmation 暂停。"""
    tools: list[Function] = []
    for spec in WRITE_TOOLS.values():
        if not _check_permission(auth, spec.permission):
            continue

        async def entrypoint(_spec=spec, **kwargs: Any) -> Any:
            started = time.perf_counter()
            try:
                current = await current_tool_auth(auth.user.id, _spec.permission)
                await check_agent_tool(current, agent_code, _spec.name)
                data = _spec.input_schema(**kwargs).model_dump(mode="json")
                result = await _spec.handler(current, data)
            except (Exception, asyncio.CancelledError) as exc:
                await write_tool_audit(
                    auth,
                    tool_name=_spec.name,
                    arguments={},
                    result=None,
                    elapsed=time.perf_counter() - started,
                    error=type(exc).__name__,
                    confirmed=True,
                    session_id=session_id,
                )
                if isinstance(exc, asyncio.CancelledError):
                    raise
                from agno.exceptions import StopAgentRun

                raise StopAgentRun("工具执行未完成") from None
            await write_tool_audit(
                auth,
                tool_name=_spec.name,
                arguments={},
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
    from app.modules.ai.chat.approval_model import AiToolApprovalModel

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
