"""AI 对话路由：会话、任务产物、对话（含 WebSocket）、运行轨迹与记忆。"""

import asyncio
import json
from typing import Annotated, Literal

from fastapi import (
    APIRouter,
    Body,
    Depends,
    File,
    Form,
    Path,
    Query,
    Request,
    Security,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import JSONResponse
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.concurrency import AI_CHAT_CONCURRENCY
from app.core.dependencies import AuthPermission, db_getter, redis_getter, websocket_authenticate
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.router_class import OperationLogRoute

from .artifact_service import AiTaskArtifactService
from .rate_limit import check_ai_chat_rate_limit, check_ai_chat_token_quota
from .schema import (
    AiChatRequestSchema,
    AiChatResponseSchema,
    AiTaskArtifactCreateSchema,
    AiTaskArtifactOutSchema,
    ChatQuerySchema,
    ChatSessionCreateSchema,
    ChatSessionOutSchema,
    ChatSessionQueryParam,
    ChatSessionUpdateSchema,
)
from .service import ChatService, get_user_model_config

router = APIRouter(route_class=OperationLogRoute)


# WebSocket 聊天所需权限（与 HTTP 对话端点保持一致）
_WS_CHAT_PERMISSION = "module_task:ai:chat:query"


def _has_chat_permission(auth: AuthSchema) -> bool:
    """校验当前用户是否具备 AI 聊天权限（超管/通配权限直接放行）"""
    user = auth.user
    if user.id is None or user.is_superuser:
        return True
    permissions = set(auth.permissions or [])
    return "*:*:*" in permissions or _WS_CHAT_PERMISSION in permissions


@router.get("/detail/{session_id}", summary="获取会话详情", response_model=ResponseSchema[ChatSessionOutSchema])
async def get_session_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:detail"]))],
    session_id: Annotated[str, Path(description="会话ID")],
) -> JSONResponse:
    service = ChatService(auth)
    result = await service.get_session(session_id=session_id)
    return SuccessResponse(data=result, msg="获取会话详情成功")


@router.get("/list", summary="查询会话列表", response_model=ResponseSchema[PageResultSchema[ChatSessionOutSchema]])
async def get_session_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[ChatSessionQueryParam, Query()],
) -> JSONResponse:
    from app.core.column_permission import apply_column_mask, load_allowed_columns

    service = ChatService(auth)
    result_dict = await service.page(
        page_no=page.page_no,
        page_size=page.page_size,
        search=search,
        order_by=page.order_by,
    )
    allowed = await load_allowed_columns(db, auth.user, "/ai/memory")
    for item in result_dict.items:
        apply_column_mask(
            item,
            allowed,
            {
                "session_id": ("session_id",),
                "title": ("title",),
                "team_name": ("team_name",),
                "user_id": ("user_id",),
                "summary": ("summary",),
                "created_at": ("created_at", "created_time"),
                "updated_at": ("updated_at", "updated_time"),
            },
        )
    return SuccessResponse(data=result_dict, msg="查询会话列表成功")


@router.post("/create", status_code=status.HTTP_201_CREATED, summary="创建会话", response_model=ResponseSchema[ChatSessionOutSchema])
async def create_session_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    data: Annotated[ChatSessionCreateSchema, Body(description="会话创建参数")],
) -> JSONResponse:
    service = ChatService(auth)
    result = await service.create(data=data)
    return SuccessResponse(data=result, msg="创建会话成功")


@router.put("/update/{session_id}", summary="更新会话", response_model=ResponseSchema[None])
async def update_session_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    session_id: Annotated[str, Path(description="会话ID")],
    data: Annotated[ChatSessionUpdateSchema, Body(description="会话更新参数")],
) -> JSONResponse:
    service = ChatService(auth)
    await service.update(session_id=session_id, data=data)
    return SuccessResponse(data=None, msg="更新会话成功")


@router.delete("/delete", summary="删除会话", response_model=ResponseSchema[None])
async def delete_session_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    session_ids: Annotated[list[str], Body(description="会话ID列表")],
) -> JSONResponse:
    service = ChatService(auth)
    await service.delete(session_ids=session_ids)
    return SuccessResponse(data=None, msg="删除会话成功")


@router.get(
    "/artifacts",
    summary="查询任务结果与附件",
    response_model=ResponseSchema[list[AiTaskArtifactOutSchema]],
)
async def list_task_artifacts_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    task_type: Annotated[Literal["chat", "workflow"], Query(description="任务类型")],
    task_id: Annotated[str, Query(min_length=1, max_length=100, description="会话ID或工作流运行ID")],
) -> JSONResponse:
    items = await AiTaskArtifactService(auth, db).list(task_type, task_id)
    return SuccessResponse(data=items, msg="查询任务产物成功")


@router.post(
    "/artifacts",
    summary="保存任务结果",
    response_model=ResponseSchema[AiTaskArtifactOutSchema],
)
async def create_task_artifact_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[AiTaskArtifactCreateSchema, Body()],
) -> JSONResponse:
    item = await AiTaskArtifactService(auth, db).create_result(data)
    return SuccessResponse(data=item, msg="任务结果已保存")


@router.post(
    "/artifacts/upload",
    summary="上传任务附件",
    response_model=ResponseSchema[AiTaskArtifactOutSchema],
)
async def upload_task_artifact_controller(
    request: Request,
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    file: Annotated[UploadFile, File(description="附件文件")],
    task_type: Annotated[Literal["chat", "workflow"], Form(description="任务类型")],
    task_id: Annotated[str, Form(min_length=1, max_length=100, description="会话ID或工作流运行ID")],
    task_title: Annotated[str | None, Form(max_length=200, description="任务标题")] = None,
) -> JSONResponse:
    item = await AiTaskArtifactService(auth, db).create_attachment(
        task_type=task_type,
        task_id=task_id,
        task_title=task_title,
        file=file,
        base_url=str(request.base_url),
    )
    return SuccessResponse(data=item, msg="附件上传成功")


@router.post("/ai-chat", summary="AI 对话（非流式）", response_model=ResponseSchema[AiChatResponseSchema])
async def ai_chat_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiChatRequestSchema, Body(description="对话请求")],
) -> JSONResponse:
    await check_ai_chat_rate_limit(redis, auth.user.id)
    await check_ai_chat_token_quota(redis, auth.user.id)
    service = ChatService(auth, redis=redis)
    # 与 WebSocket 流式一致：优先使用用户激活的模型配置
    model_config = await get_user_model_config(redis, auth.user.id)
    result = await service.chat_non_stream(
        message=data.message,
        session_id=data.session_id,
        model_config=model_config,
        use_tools=data.use_tools,
        mode=data.mode,
        agent_code=data.agent_code,
        skill_codes=data.skill_codes,
        mcp_server_codes=data.mcp_server_codes,
    )
    return SuccessResponse(
        data=AiChatResponseSchema(
            response=result["response"],
            session_id=result["session_id"],
            function_calls=result.get("function_calls"),
            action=result.get("action"),
        ),
        msg="对话成功",
    )


async def _send_error_and_close(websocket: WebSocket, message: str) -> None:
    """发送错误消息并关闭连接"""
    try:
        await websocket.send_text(f"错误: {message}")
    except RuntimeError:
        pass
    finally:
        try:
            await websocket.close()
        except RuntimeError:
            pass


@router.websocket("/ws", name="WebSocket聊天")
async def websocket_chat_controller(websocket: WebSocket) -> None:
    """WebSocket 聊天接口。

    支持的消息格式（JSON）：
    - 对话：{"message": "...", "session_id": "...", "files": [...]}
    - 停止：{"action": "stop", "session_id": "..."}

    ws://127.0.0.1:8001/api/v1/task/ai/chat/ws

    令牌优先通过 Sec-WebSocket-Protocol 携带（不会进入网关/服务的 access log）：
      new WebSocket(url, ["access_token", "access_token." + jwt])
    小程序等无法自定义子协议的客户端，可用 ?token= 兜底。
    """
    # 握手阶段完成认证；未 accept 前无法发送业务报文，失败直接关闭
    try:
        auth, subprotocol = await websocket_authenticate(websocket)
    except Exception as e:
        logger.warning("WebSocket认证失败: {}", e)
        await websocket.close(code=4001, reason="无效令牌")
        return

    # 权限校验：与 HTTP 对话端点一致，未授权用户拒绝握手
    if not _has_chat_permission(auth):
        logger.warning("WebSocket权限不足: 用户={}", auth.user.username)
        await websocket.close(code=4003, reason="无权限")
        return

    await websocket.accept(subprotocol=subprotocol)

    active: asyncio.Task[None] | None = None
    incoming: asyncio.Task[str] | None = None
    session_id: str | None = None

    async def generate(query: ChatQuerySchema) -> None:
        model_config = await get_user_model_config(redis, auth.user.id)
        stream = chat_service.chat_query(query=query, model_config=model_config)
        try:
            async for chunk in stream:
                if chunk:
                    await websocket.send_text(chunk)
        finally:
            await stream.aclose()

    try:
        redis = websocket.app.state.redis
        logger.info("WebSocket连接已建立: {} - 用户: {}", websocket.client, auth.user.username or "未认证")

        chat_service = ChatService(auth, redis=redis)

        # 消息循环
        while True:
            try:
                if incoming is None:
                    incoming = asyncio.create_task(websocket.receive_text())
                if active is not None:
                    await asyncio.wait((incoming, active), return_when=asyncio.FIRST_COMPLETED)
                    if active.done():
                        await active
                        active = None
                        await websocket.send_text("[DONE]")
                data = await incoming
                incoming = None
                try:
                    message_data = json.loads(data)
                    query = ChatQuerySchema(**message_data)
                except json.JSONDecodeError:
                    logger.warning("收到非JSON消息: {}", data)
                    await websocket.send_text("消息格式错误，请发送JSON格式的消息")
                    continue
                except Exception as e:
                    logger.warning("消息校验失败: {}", e)
                    await websocket.send_text(f"消息格式错误: {e}")
                    continue

                # 处理停止指令
                if query.action == "stop":
                    if active is not None and query.session_id == session_id:
                        await chat_service.cancel_stream()
                        active.cancel()
                        await asyncio.gather(active, return_exceptions=True)
                        active = None
                        await websocket.send_text("[STOPPED]")
                    elif active is None and query.session_id is None:
                        await websocket.send_text("当前没有正在进行的生成任务")
                    continue

                # 同一连接只允许一个生成任务，防止多个会话的输出交错。
                if active is None:
                    if redis is not None:
                        try:
                            await check_ai_chat_rate_limit(redis, auth.user.id)
                            await check_ai_chat_token_quota(redis, auth.user.id)
                        except CustomException as exc:
                            await websocket.send_text(f"错误: {exc.msg}")
                            continue
                    session_id = query.session_id
                    active = asyncio.create_task(generate(query))

            except WebSocketDisconnect:
                logger.info("WebSocket连接已断开: {}", websocket.client)
                return

    except CustomException as e:
        # 业务异常（认证已前置，多为会话/模型配置异常）
        logger.warning("WebSocket业务异常: {}", e.msg)
        await _send_error_and_close(websocket, e.msg)
    except Exception as e:
        # 未知异常
        logger.exception("WebSocket未知异常: {}", e)
        await _send_error_and_close(websocket, "服务器内部错误")
    finally:
        if active is not None and not active.done():
            await chat_service.cancel_stream()
        tasks = [task for task in (incoming, active) if task is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
