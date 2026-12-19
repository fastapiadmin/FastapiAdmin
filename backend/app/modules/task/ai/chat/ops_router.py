"""AI 运维值班、工具与审批路由。"""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Security
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.concurrency import AI_CHAT_CONCURRENCY
from app.core.dependencies import AuthPermission, db_getter, redis_getter
from app.core.exceptions import CustomException
from app.core.router_class import OperationLogRoute
from app.modules.system.log.schema import OperationLogOutSchema, OperationLogQueryParam
from app.modules.system.log.service import OperationLogService

from .schema import (
    AiHitlTicketDecisionSchema,
    AiOpsDigestSchema,
    AiOpsFollowupConfirmSchema,
    AiOpsFollowupPendingSchema,
    AiOpsFollowupStartSchema,
    AiToolConfirmSchema,
    AiToolPendingSchema,
    AiToolSchema,
)

router = APIRouter(route_class=OperationLogRoute)


@router.get("/tools", summary="列出可用的只读工具（AI 助手能力清单）", response_model=ResponseSchema[list[AiToolSchema]])
async def list_ai_tools_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    from app.modules.task.ai.tools.registry import build_readonly_tools

    tools = build_readonly_tools(auth, redis)
    result = [
        AiToolSchema(
            name=spec.name,
            description=spec.description,
            permission=spec.permission,
            risk=spec.risk,
            requires_confirmation=spec.requires_confirmation,
        )
        for spec in tools
    ]
    return SuccessResponse(data=result, msg="查询可用工具成功")


@router.post(
    "/ops/digest",
    summary="运行 AI 运维值班 Workflow",
    response_model=ResponseSchema[AiOpsDigestSchema],
)
async def run_ops_digest_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    from app.modules.task.ai.ops.workflow import run_ops_digest

    result = await run_ops_digest(auth, redis)
    return SuccessResponse(data=result, msg="运维值班摘要生成成功")


@router.post(
    "/ops/followup/start",
    summary="启动 AI 值班跟进（原生 HITL，暂停等待确认）",
    response_model=ResponseSchema[AiOpsFollowupStartSchema],
)
async def start_ops_followup_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    from app.modules.task.ai.ops.followup import start_followup

    try:
        result = await start_followup(auth, redis)
    except ValueError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="已暂停，等待确认")


@router.get(
    "/ops/followup/pending",
    summary="列出当前用户待确认的 HITL 跟进",
    response_model=ResponseSchema[list[AiOpsFollowupPendingSchema]],
)
async def list_ops_followup_pending_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    from app.modules.task.ai.ops.followup import list_pending_followups

    result = await list_pending_followups(auth, redis)
    return SuccessResponse(data=result, msg="查询待确认跟进成功")


@router.post(
    "/ops/followup/confirm",
    summary="确认并继续 AI 值班跟进",
    response_model=ResponseSchema[dict],
)
async def confirm_ops_followup_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiOpsFollowupConfirmSchema, Body(description="暂停的 run_id")],
) -> JSONResponse:
    from app.modules.task.ai.ops.followup import confirm_followup

    try:
        result = await confirm_followup(auth, redis, data.run_id)
    except PermissionError as exc:
        raise CustomException(msg=str(exc)) from exc
    except ValueError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="跟进流程已完成")


@router.get(
    "/tools/audits",
    summary="分页查询 AI 工具执行审计",
    response_model=ResponseSchema[PageResultSchema[OperationLogOutSchema]],
)
async def list_ai_tools_audits_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    tool_name: Annotated[str | None, Query(max_length=64, description="按工具名筛选")] = None,
) -> JSONResponse:
    # 普通用户只能看自己的 AI 工具记录；拥有日志查询权限的管理员可查看全部
    search = OperationLogQueryParam()
    permissions = set(getattr(auth, "permissions", None) or [])
    can_view_all = bool(getattr(auth.user, "is_superuser", False)) or "module_system:log:query" in permissions
    if not can_view_all:
        search.username = auth.user.username
    search.request_path = f"/ai/tool/{tool_name}" if tool_name else "/ai/tool/"
    result = await OperationLogService(auth, db).page(
        page_no=page.page_no,
        page_size=page.page_size,
        search=search,
        order_by=page.order_by,
    )
    return SuccessResponse(data=result, msg="查询 AI 工具审计成功")


@router.get(
    "/approvals/pending",
    summary="聚合当前用户待确认的 HITL 与写操作",
    response_model=ResponseSchema[dict],
)
async def list_pending_approvals_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    from sqlalchemy import select

    from app.modules.task.ai.management.model import AiWorkflowRunModel
    from app.modules.task.ai.ops.followup import list_pending_followups
    from app.modules.task.ai.tools.write_tools import list_pending_tools

    hitl = await list_pending_followups(auth, redis)
    tools = await list_pending_tools(auth, redis)
    rows = (
        (
            await db.execute(
                select(AiWorkflowRunModel)
                .where(
                    AiWorkflowRunModel.status == "paused",
                    AiWorkflowRunModel.created_id == auth.user.id,
                    AiWorkflowRunModel.is_deleted.is_(False),
                )
                .order_by(AiWorkflowRunModel.created_time.desc())
                .limit(20)
            )
        )
        .scalars()
        .all()
    )
    workflows = [
        {
            "run_id": row.agno_run_id,
            "workflow_id": row.workflow_id,
            "workflow_code": row.workflow_code,
            "workflow_name": row.workflow_name,
            "session_id": row.session_id,
            "requirements": row.requirements or [],
            "created_time": row.created_time.isoformat() if row.created_time else None,
        }
        for row in rows
    ]
    return SuccessResponse(
        data={
            "hitl": hitl,
            "tools": tools,
            "workflows": workflows,
            "total": len(hitl) + len(tools) + len(workflows),
        },
        msg="查询待审批操作成功",
    )


@router.get(
    "/tools/pending",
    summary="列出当前用户待确认的 AI 写操作",
    response_model=ResponseSchema[list[AiToolPendingSchema]],
)
async def list_pending_ai_tools_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    from app.modules.task.ai.tools.write_tools import list_pending_tools

    result = await list_pending_tools(auth, redis)
    return SuccessResponse(data=result, msg="查询待确认操作成功")


@router.post(
    "/tools/confirm",
    summary="确认并执行 AI 写工具",
    response_model=ResponseSchema[dict],
)
async def confirm_ai_tool_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiToolConfirmSchema, Body(description="确认令牌")],
) -> JSONResponse:
    from app.modules.task.ai.tools.write_tools import confirm_tool

    try:
        result = await confirm_tool(auth, redis, data.confirmation_id)
    except PermissionError as exc:
        raise CustomException(msg=str(exc)) from exc
    except ValueError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="工具执行成功")


@router.post(
    "/hitl/tickets/{ticket_id}/decision",
    summary="在系统工单里确认或拒绝 AI 待确认项",
    response_model=ResponseSchema[dict],
)
async def decide_hitl_ticket_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    redis: Annotated[Redis, Depends(redis_getter)],
    ticket_id: Annotated[int, Path(ge=1)],
    data: Annotated[AiHitlTicketDecisionSchema, Body(description="确认结果")],
) -> JSONResponse:
    from app.modules.task.ai.chat.hitl_ticket import decide_hitl_ticket

    try:
        result = await decide_hitl_ticket(auth, db, redis, ticket_id, data.approved)
    except PermissionError as exc:
        raise CustomException(msg=str(exc)) from exc
    except ValueError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="AI 待确认项已处理")
