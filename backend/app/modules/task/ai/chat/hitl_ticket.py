"""AI HITL（暂停待确认）与系统工单的桥接。

Agno 的 ``requires_confirmation`` / ``HumanReview`` 暂停会生成一条「AI 待确认」系统
工单作为待办与审计记录；在工单里确认或拒绝即可恢复 / 取消对应的 Agno 暂停。
工单 ``description`` 用 ``ai-hitl:<kind>:<run_id>`` 标记关联到暂停项。
"""

from __future__ import annotations

from typing import Any

from app.core.base_schema import AuthSchema
from app.core.logger import logger
from app.modules.system.ticket.schema import TicketCreateSchema, TicketUpdateSchema
from app.modules.system.ticket.service import TicketService

HITL_TICKET_MARK = "ai-hitl:"
HITL_KIND_TOOL = "tool"
HITL_KIND_FOLLOWUP = "followup"
HITL_KIND_WORKFLOW = "workflow"


def hitl_ticket_mark(kind: str, run_id: str) -> str:
    """工单 description 上的 AI 待确认标记。"""
    return f"{HITL_TICKET_MARK}{kind}:{run_id}"


def parse_hitl_ticket_mark(description: str | None) -> tuple[str, str] | None:
    """从工单描述解析 ``(kind, run_id)``；不是 AI 待确认工单时返回 None。"""
    if not description or not description.startswith(HITL_TICKET_MARK):
        return None
    kind, _, run_id = description[len(HITL_TICKET_MARK) :].partition(":")
    if not kind or not run_id:
        return None
    return kind, run_id


async def create_hitl_ticket(
    auth: AuthSchema,
    db: Any,
    *,
    kind: str,
    run_id: str,
    title: str,
    content: str,
    summary: str,
) -> int | None:
    """创建「AI 待确认」工单；失败只记日志，不阻断 AI 暂停流程。"""
    try:
        ticket = await TicketService(auth, db).create(
            TicketCreateSchema(
                title=title[:200],
                ticket_type="other",
                summary=summary[:255],
                ticket_content=content,
                description=hitl_ticket_mark(kind, run_id)[:255],
            )
        )
        return int(ticket.id) if ticket.id is not None else None
    except Exception as exc:  # 工单是辅助记录，不能影响 HITL 本身的暂停与确认
        logger.warning("创建 AI HITL 工单失败: kind={} run_id={} error={}", kind, run_id, exc)
        return None


async def close_hitl_ticket(
    auth: AuthSchema,
    db: Any,
    ticket_id: int | None,
    *,
    approved: bool,
    reply: str,
) -> None:
    """确认 / 拒绝后回写工单状态：确认 → 已完成(2)，拒绝 / 过期 → 已关闭(3)。"""
    if not ticket_id:
        return
    # begin_nested 会先 flush 主事务；审批本身写入失败必须向外传播，不能误判为工单失败。
    await db.flush()
    status = 2 if approved else 3
    try:
        async with db.begin_nested():
            await TicketService(auth, db).update(
                id=int(ticket_id),
                data=TicketUpdateSchema(status=status, reply=reply[:500]),
            )
    except Exception as exc:
        logger.warning("回写 AI HITL 工单状态失败: ticket_id={} status={} error={}", ticket_id, status, type(exc).__name__)


async def find_hitl_ticket(auth: AuthSchema, db: Any, *, kind: str, run_id: str) -> int | None:
    """按 ``(kind, run_id)`` 找到最新的关联 AI 待确认工单 id（重复暂停会留下多张工单）。"""
    from app.modules.system.ticket.crud import TicketCRUD

    rows = await TicketCRUD(auth, db).get_list(
        search={"description": hitl_ticket_mark(kind, run_id)},
        order_by=[{"id": "desc"}],
    )
    if not rows:
        return None
    return int(rows[0].id)


async def close_hitl_ticket_by_mark(auth: AuthSchema, db: Any, *, kind: str, run_id: str, approved: bool, reply: str) -> None:
    ticket_id = await find_hitl_ticket(auth, db, kind=kind, run_id=run_id)
    await close_hitl_ticket(auth, db, ticket_id, approved=approved, reply=reply)


async def _decide_workflow(auth: AuthSchema, db: Any, redis: Any, run_id: str, approved: bool) -> dict[str, Any]:
    from app.modules.task.ai.management.crud import AiWorkflowRunCRUD
    from app.modules.task.ai.management.service import AiWorkflowService

    # 走 CRUD 的查询条件会应用数据权限（created_id），避免凭手工工单描述处理别人的暂停项。
    rows = await AiWorkflowRunCRUD(auth, db).get_list(
        search={"agno_run_id": run_id, "status": "paused"},
        order_by=[{"id": "desc"}],
    )
    if not rows:
        raise ValueError("AI Workflow 待确认记录不存在或已处理")
    row = rows[0]
    requirements = row.requirements or []
    step_id = (requirements[0] or {}).get("step_id") if requirements else None
    if not step_id:
        raise ValueError("AI Workflow 暂停项缺少步骤信息")
    return await AiWorkflowService(auth, db).resume(
        id=row.workflow_id,
        run_id=run_id,
        session_id=row.session_id,
        step_id=step_id,
        confirmed=approved,
        redis=redis,
    )


async def decide_hitl_ticket(auth: AuthSchema, db: Any, redis: Any, ticket_id: int, approved: bool) -> dict[str, Any]:
    """在系统工单里确认或拒绝一条 AI 待确认项，并恢复 / 取消对应的 Agno 暂停。"""
    from app.modules.system.ticket.model import TicketModel

    ticket = await TicketService(auth, db).detail(id=ticket_id)
    if ticket.created_id is not None and ticket.created_id != getattr(auth.user, "id", None) and not getattr(auth.user, "is_superuser", False):
        raise PermissionError("只有工单创建人或管理员可以处理 AI 待确认项")
    # TicketOutSchema 不暴露 description，工单标记需从模型读取。
    ticket_row = await db.get(TicketModel, ticket_id)
    mark = parse_hitl_ticket_mark(getattr(ticket_row, "description", None))
    if ticket_row is None:
        raise ValueError("工单不存在")
    if mark is None:
        raise ValueError("该工单不是 AI 待确认工单")
    kind, run_id = mark
    if kind == HITL_KIND_TOOL:
        from app.modules.task.ai.tools.write_tools import confirm_tool, reject_tool

        if approved:
            return await confirm_tool(auth, redis, run_id)
        return await reject_tool(auth, redis, run_id)
    if kind == HITL_KIND_FOLLOWUP:
        from app.modules.task.ai.ops.followup import confirm_followup, reject_followup

        if approved:
            return await confirm_followup(auth, redis, run_id)
        return await reject_followup(auth, redis, run_id)
    if kind == HITL_KIND_WORKFLOW:
        return await _decide_workflow(auth, db, redis, run_id, approved)
    raise ValueError(f"未知的 AI 待确认类型: {kind}")
