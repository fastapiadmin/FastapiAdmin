import asyncio
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Request, Security
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import db_getter, get_current_user
from app.core.router_class import OperationLogRoute
from app.core.sse_manager import SSE_QUEUE_MAX_SIZE

from .schema import (
    MessageFeedItemSchema,
    MessageFeedReadSchema,
    MessageFeedTypeCountSchema,
    MessageOutSchema,
    MessageQueryParam,
    MessageReadSchema,
    MessageUnreadSchema,
)
from .service import MessageService
from .stream import message_stream_manager

MessageRouter = APIRouter(route_class=OperationLogRoute, prefix="/message", tags=["站内消息"])


@MessageRouter.get("/list", summary="我的站内消息列表", response_model=ResponseSchema[PageResultSchema[MessageOutSchema]])
async def get_message_list_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[MessageQueryParam, Query()],
) -> JSONResponse:
    """当前登录用户的消息列表，按时间倒序。"""
    result_dict = await MessageService(auth, db).page(
        page_no=page.page_no,
        page_size=page.page_size,
        search=search,
    )
    return SuccessResponse(data=result_dict, msg="查询站内消息成功")


@MessageRouter.get("/unread-count", summary="我的未读消息数", response_model=ResponseSchema[MessageUnreadSchema])
async def get_message_unread_count_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    """当前登录用户的未读消息数（顶栏红点）。"""
    unread = await MessageService(auth, db).unread_count()
    return SuccessResponse(data=MessageUnreadSchema(unread=unread), msg="获取未读消息数成功")


@MessageRouter.get(
    "/feed/list",
    summary="统一消息中心列表",
    response_model=ResponseSchema[PageResultSchema[MessageFeedItemSchema]],
)
async def get_message_feed_list_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[MessageQueryParam, Query()],
) -> JSONResponse:
    """当前用户的统一消息：站内消息 + 已发布公告/通知。"""
    result = await MessageService(auth, db).feed_page(
        page_no=page.page_no,
        page_size=page.page_size,
        search=search,
    )
    return SuccessResponse(data=result, msg="查询消息中心成功")


@MessageRouter.get(
    "/feed/unread-count",
    summary="统一消息中心未读数",
    response_model=ResponseSchema[MessageUnreadSchema],
)
async def get_message_feed_unread_count_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    """当前用户的统一未读数（站内消息 + 已发布公告/通知）。"""
    unread = await MessageService(auth, db).feed_unread_count()
    return SuccessResponse(data=MessageUnreadSchema(unread=unread), msg="获取未读消息数成功")


@MessageRouter.get(
    "/feed/type-counts",
    summary="统一消息中心各类型数量",
    response_model=ResponseSchema[list[MessageFeedTypeCountSchema]],
)
async def get_message_feed_type_counts_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    """当前用户统一消息的各类型总数与未读数。"""
    items = await MessageService(auth, db).feed_type_counts()
    return SuccessResponse(data=items, msg="获取消息类型统计成功")


@MessageRouter.post(
    "/feed/read",
    summary="标记统一消息已读",
    response_model=ResponseSchema[MessageUnreadSchema],
)
async def mark_message_feed_read_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[MessageFeedReadSchema, Body(description="按来源传ID，都缺省表示全部")],
) -> JSONResponse:
    """标记当前用户消息已读：message_ids / notice_ids 可选，都缺省标记全部。"""
    unread = await MessageService(auth, db).feed_mark_read(
        message_ids=data.message_ids,
        notice_ids=data.notice_ids,
    )
    return SuccessResponse(data=MessageUnreadSchema(unread=unread), msg="标记消息已读成功")


@MessageRouter.post("/read", summary="标记消息已读", response_model=ResponseSchema[MessageUnreadSchema])
async def mark_message_read_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[MessageReadSchema, Body(description="消息ID列表，缺省表示全部")],
) -> JSONResponse:
    """标记当前用户的消息已读：传 message_ids 标指定消息，不传则全部未读消息。"""
    unread = await MessageService(auth, db).mark_read(message_ids=data.message_ids)
    return SuccessResponse(data=MessageUnreadSchema(unread=unread), msg="标记消息已读成功")


@MessageRouter.get("/stream", summary="站内消息实时流(SSE)", response_class=EventSourceResponse)
async def message_stream_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    request: Request,
) -> AsyncGenerator[ServerSentEvent, None]:
    """当前用户的站内消息实时通道：仅发送轻量未读变化信号，内容以数据库为准。"""
    queue: asyncio.Queue = asyncio.Queue(maxsize=SSE_QUEUE_MAX_SIZE)
    message_stream_manager.connect(auth.user.id, queue, redis=getattr(request.app.state, "redis", None))
    try:
        while True:
            message = await queue.get()
            yield ServerSentEvent(event=str(message.get("type", "message")), data=message.get("data", message))
    finally:
        message_stream_manager.disconnect(auth.user.id, queue)
