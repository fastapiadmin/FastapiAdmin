"""AI 运行轨迹与用户记忆路由。"""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Security
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema
from app.core.dependencies import AuthPermission, db_getter
from app.core.exceptions import CustomException
from app.core.router_class import OperationLogRoute

from .schema import AiMemoryDeleteSchema

router = APIRouter(route_class=OperationLogRoute)


@router.get(
    "/trace/list",
    summary="查询当前用户的 AI 运行轨迹",
    response_model=ResponseSchema[dict],
)
async def trace_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    session_id: Annotated[str | None, Query(max_length=100)] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> JSONResponse:
    from app.core.column_permission import apply_column_mask, load_allowed_columns
    from app.modules.task.ai.chat.crud import _get_agno_db

    traces, total = await _get_agno_db().get_traces(
        user_id=auth.user.username or "user",
        session_id=session_id,
        limit=page_size,
        page=page,
    )
    items = [item.to_dict() for item in traces]
    allowed = await load_allowed_columns(db, auth.user, "/ai/run")
    for item in items:
        apply_column_mask(
            item,
            allowed,
            {
                "name": ("name",),
                "status": ("status",),
                "duration_ms": ("duration_ms",),
                "total_spans": ("total_spans",),
                "start_time": ("start_time",),
            },
        )
    return SuccessResponse(data={"total": total, "items": items}, msg="查询运行轨迹成功")


@router.get(
    "/trace/detail/{trace_id}",
    summary="查询运行轨迹详情",
    response_model=ResponseSchema[dict],
)
async def trace_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    trace_id: Annotated[str, Path(min_length=1, max_length=64)],
) -> JSONResponse:
    from app.modules.task.ai.chat.crud import _get_agno_db

    db = _get_agno_db()
    trace = await db.get_trace(trace_id=trace_id)
    if trace is None or trace.user_id != (auth.user.username or "user"):
        raise CustomException(msg="运行轨迹不存在")
    spans = await db.get_spans(trace_id=trace_id, limit=200)
    return SuccessResponse(
        data={
            "trace": trace.to_dict(),
            "spans": [item.to_dict() for item in spans],
        },
        msg="查询运行轨迹详情成功",
    )


@router.get(
    "/memory/list",
    summary="查看当前用户的 AI 记忆",
    response_model=ResponseSchema[list[dict]],
)
async def memory_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.chat.crud import _get_agno_db

    db = _get_agno_db()
    memories = await db.get_user_memories(user_id=auth.user.username or "user", limit=100)
    return SuccessResponse(
        data=[item.to_dict() for item in memories if hasattr(item, "to_dict")],
        msg="查询 AI 记忆成功",
    )


@router.delete(
    "/memory/delete",
    summary="删除当前用户的 AI 记忆",
    response_model=ResponseSchema[dict],
)
async def memory_delete_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:memory:delete"]))],
    data: Annotated[AiMemoryDeleteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.crud import _get_agno_db

    db = _get_agno_db()
    memory_ids = data.memory_ids
    if not memory_ids:
        memories = await db.get_user_memories(user_id=auth.user.username or "user", limit=1000)
        memory_ids = [item.memory_id for item in memories if getattr(item, "memory_id", None)]
    if memory_ids:
        await db.delete_user_memories(memory_ids=memory_ids, user_id=auth.user.username or "user")
    return SuccessResponse(data={"deleted": len(memory_ids)}, msg="AI 记忆已删除")
