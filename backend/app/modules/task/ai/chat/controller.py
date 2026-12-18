import asyncio
import json
from typing import Annotated, Any, Literal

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
from app.modules.system.log.schema import OperationLogOutSchema, OperationLogQueryParam
from app.modules.system.log.service import OperationLogService

from .artifact_service import AiTaskArtifactService
from .schema import (
    AiAnswerEvalSchema,
    AiChatRequestSchema,
    AiChatResponseSchema,
    AiEvalCaseSetDeleteSchema,
    AiEvalCaseSetSchema,
    AiEvalDeleteSchema,
    AiEvalSuiteSchema,
    AiKnowledgeAskSchema,
    AiKnowledgeDeleteSchema,
    AiKnowledgeIngestSchema,
    AiKnowledgeReindexSchema,
    AiKnowledgeSearchSchema,
    AiKnowledgeUpdateSchema,
    AiMemoryDeleteSchema,
    AiModelConfigListResponse,
    AiModelConfigSchema,
    AiModelOptionSchema,
    AiModelProbeSchema,
    AiModelTestResultSchema,
    AiModelTestSchema,
    AiOpsDigestSchema,
    AiOpsFollowupConfirmSchema,
    AiOpsFollowupPendingSchema,
    AiOpsFollowupStartSchema,
    AiRetrievalEvalSchema,
    AiTaskArtifactCreateSchema,
    AiTaskArtifactOutSchema,
    AiToolConfirmSchema,
    AiToolPendingSchema,
    AiToolSchema,
    ChatQuerySchema,
    ChatSessionCreateSchema,
    ChatSessionOutSchema,
    ChatSessionQueryParam,
    ChatSessionUpdateSchema,
)
from .service import (
    AiModelConfigService,
    ChatService,
    get_user_model_config,
    probe_available_models,
    probe_model_connection,
)

ChatRouter = APIRouter(route_class=OperationLogRoute, prefix="/ai/chat", tags=["任务管理 / AI"])

# WebSocket 聊天所需权限（与 HTTP 对话端点保持一致）
_WS_CHAT_PERMISSION = "module_task:ai:chat:query"


def _has_chat_permission(auth: AuthSchema) -> bool:
    """校验当前用户是否具备 AI 聊天权限（超管/通配权限直接放行）"""
    user = auth.user
    if user.id is None or user.is_superuser:
        return True
    permissions = set(auth.permissions or [])
    return "*:*:*" in permissions or _WS_CHAT_PERMISSION in permissions


@ChatRouter.post(
    "/knowledge/eval/cases/save",
    summary="保存评测用例集",
    response_model=ResponseSchema[dict],
)
async def save_case_set_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    data: Annotated[AiEvalCaseSetSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import save_case_set

    record_id = await save_case_set(auth, data.name, [item.model_dump() for item in data.cases])
    return SuccessResponse(data={"id": record_id}, msg="评测用例集已保存")


@ChatRouter.get(
    "/knowledge/eval/cases/list",
    summary="查询评测用例集",
    response_model=ResponseSchema[list[dict]],
)
async def list_case_sets_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import list_case_sets

    return SuccessResponse(data=await list_case_sets(auth), msg="查询评测用例集成功")


@ChatRouter.delete(
    "/knowledge/eval/cases/delete",
    summary="删除评测用例集",
    response_model=ResponseSchema[dict],
)
async def delete_case_set_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    data: Annotated[AiEvalCaseSetDeleteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import delete_case_set

    return SuccessResponse(
        data={"deleted": await delete_case_set(auth, data.record_id)},
        msg="评测用例集已删除",
    )


@ChatRouter.get(
    "/knowledge/eval/list",
    summary="查询当前用户的评测记录",
    response_model=ResponseSchema[list[dict]],
)
async def eval_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import list_eval_records

    return SuccessResponse(data=await list_eval_records(auth), msg="查询评测记录成功")


@ChatRouter.delete(
    "/knowledge/eval/delete",
    summary="删除评测记录",
    response_model=ResponseSchema[dict],
)
async def eval_delete_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    data: Annotated[AiEvalDeleteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import delete_eval_record

    return SuccessResponse(data={"deleted": await delete_eval_record(auth, data.record_id)}, msg="评测记录已删除")


@ChatRouter.post(
    "/knowledge/retrieval/eval",
    summary="评测知识库检索命中率（hit@k / MRR）",
    response_model=ResponseSchema[dict],
)
async def evaluate_retrieval_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    data: Annotated[AiRetrievalEvalSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import evaluate_retrieval

    try:
        cases = [item.model_dump() for item in data.cases]
        result = await evaluate_retrieval(auth, cases, data.top_k)
        from app.modules.task.ai.chat.evaluation import save_eval_record

        result["eval_id"] = await save_eval_record(auth, "retrieval", "检索评测", cases, result)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="检索评测完成")


@ChatRouter.post(
    "/knowledge/answer/eval",
    summary="评测知识库回答质量",
    response_model=ResponseSchema[dict],
)
async def evaluate_answer_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiAnswerEvalSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import evaluate_answer

    try:
        result = await evaluate_answer(
            auth,
            redis,
            data.query,
            data.answer,
            data.expected_answer,
            data.criteria,
        )
        from app.modules.task.ai.chat.evaluation import save_eval_record

        result["eval_id"] = await save_eval_record(
            auth,
            "answer",
            "回答评测",
            {
                "query": data.query,
                "answer": data.answer,
                "expected_answer": data.expected_answer,
            },
            result,
        )
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="回答评测完成")


@ChatRouter.get(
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


@ChatRouter.get(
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


@ChatRouter.get(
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


@ChatRouter.delete(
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


@ChatRouter.get("/detail/{session_id}", summary="获取会话详情", response_model=ResponseSchema[ChatSessionOutSchema])
async def get_session_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:detail"]))],
    session_id: Annotated[str, Path(description="会话ID")],
) -> JSONResponse:
    service = ChatService(auth)
    result = await service.get_session(session_id=session_id)
    return SuccessResponse(data=result, msg="获取会话详情成功")


@ChatRouter.get("/list", summary="查询会话列表", response_model=ResponseSchema[PageResultSchema[ChatSessionOutSchema]])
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


@ChatRouter.post("/create", status_code=status.HTTP_201_CREATED, summary="创建会话", response_model=ResponseSchema[ChatSessionOutSchema])
async def create_session_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    data: Annotated[ChatSessionCreateSchema, Body(description="会话创建参数")],
) -> JSONResponse:
    service = ChatService(auth)
    result = await service.create(data=data)
    return SuccessResponse(data=result, msg="创建会话成功")


@ChatRouter.put("/update/{session_id}", summary="更新会话", response_model=ResponseSchema[None])
async def update_session_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    session_id: Annotated[str, Path(description="会话ID")],
    data: Annotated[ChatSessionUpdateSchema, Body(description="会话更新参数")],
) -> JSONResponse:
    service = ChatService(auth)
    await service.update(session_id=session_id, data=data)
    return SuccessResponse(data=None, msg="更新会话成功")


@ChatRouter.delete("/delete", summary="删除会话", response_model=ResponseSchema[None])
async def delete_session_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    session_ids: Annotated[list[str], Body(description="会话ID列表")],
) -> JSONResponse:
    service = ChatService(auth)
    await service.delete(session_ids=session_ids)
    return SuccessResponse(data=None, msg="删除会话成功")


@ChatRouter.get(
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


@ChatRouter.post(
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


@ChatRouter.post(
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


@ChatRouter.post("/ai-chat", summary="AI 对话（非流式）", response_model=ResponseSchema[AiChatResponseSchema])
async def ai_chat_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiChatRequestSchema, Body(description="对话请求")],
) -> JSONResponse:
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


@ChatRouter.get("/model", summary="获取 AI 模型配置列表", response_model=ResponseSchema[AiModelConfigListResponse])
async def list_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    result = await service.list_configs()
    return SuccessResponse(data=result, msg="获取模型配置列表成功")


@ChatRouter.post("/model", status_code=status.HTTP_201_CREATED, summary="新增一个 AI 模型配置", response_model=ResponseSchema[dict[str, Any]])
async def create_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    data: Annotated[AiModelConfigSchema, Body(description="模型配置参数")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    result = await service.create(data)
    return SuccessResponse(data=result, msg="模型配置已新增")


@ChatRouter.put("/model/{config_id}", summary="更新指定 ID 的 AI 模型配置", response_model=ResponseSchema[dict[str, Any]])
async def update_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    config_id: Annotated[str, Path(description="配置项 ID")],
    data: Annotated[AiModelConfigSchema, Body(description="模型配置参数")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    result = await service.update(config_id, data)
    return SuccessResponse(data=result, msg="模型配置已更新")


@ChatRouter.delete("/model/{config_id}", summary="删除指定 ID 的 AI 模型配置", response_model=ResponseSchema[None])
async def delete_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    config_id: Annotated[str, Path(description="配置项 ID")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    await service.delete(config_id)
    return SuccessResponse(data=None, msg="模型配置已删除")


@ChatRouter.post("/model/{config_id}/activate", summary="切换激活的 AI 模型配置", response_model=ResponseSchema[None])
async def activate_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    config_id: Annotated[str, Path(description="配置项 ID；传 __default__ 使用系统默认")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    await service.set_active(config_id)
    return SuccessResponse(data=None, msg="已切换模型")


@ChatRouter.post(
    "/model/available",
    summary="拉取接口可用模型列表（按填写中的接口与密钥，不落库）",
    response_model=ResponseSchema[list[AiModelOptionSchema]],
)
async def list_available_models_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    data: Annotated[AiModelProbeSchema, Body(description="接口地址与密钥")],
) -> JSONResponse:
    result = await probe_available_models(data.base_url, data.api_key)
    return SuccessResponse(data=result, msg="拉取模型列表成功")


@ChatRouter.post(
    "/model/test",
    summary="测试 AI 接口连通性（按填写中的参数探测，不落库）",
    response_model=ResponseSchema[AiModelTestResultSchema],
)
async def test_model_connection_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    data: Annotated[AiModelTestSchema, Body(description="接口地址、密钥与模型 ID")],
) -> JSONResponse:
    result = await probe_model_connection(data.base_url, data.api_key, data.model_id)
    return SuccessResponse(data=result, msg="连通性测试通过")


@ChatRouter.get("/tools", summary="列出可用的只读工具（AI 助手能力清单）", response_model=ResponseSchema[list[AiToolSchema]])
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


@ChatRouter.post(
    "/knowledge/text",
    summary="写入知识库文本（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def ingest_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    data: Annotated[AiKnowledgeIngestSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import ingest_text

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    try:
        result = await ingest_text(
            data.title, data.content, data.source, data.visibility, data.role_ids
        )
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识已写入")


@ChatRouter.get(
    "/knowledge/list",
    summary="列出知识库文档（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def list_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import list_documents

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    try:
        result = await list_documents()
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="查询知识库成功")


@ChatRouter.delete(
    "/knowledge/delete",
    summary="删除知识库文档（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def delete_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    data: Annotated[AiKnowledgeDeleteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import delete_document

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    try:
        result = await delete_document(data.name)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识文档已删除")


@ChatRouter.post(
    "/knowledge/upload",
    summary="上传 PDF/Word/TXT/Markdown 到知识库（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def upload_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:create"]))],
    file: Annotated[UploadFile, File(description="知识库文档")],
    visibility: Annotated[str, Query(pattern="^(public|admin|roles)$")] = "public",
    role_ids: Annotated[str, Query(max_length=500, description="角色 ID，逗号分隔")] = "",
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import ingest_file

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    content = await file.read()
    if len(content) > 20 * 1024 * 1024:
        raise CustomException(msg="文件不能超过 20MB")
    parsed_role_ids = [int(x) for x in role_ids.split(",") if x.strip().isdigit()]
    if visibility == "roles" and not parsed_role_ids:
        raise CustomException(msg="角色可见文档必须至少选择一个角色")
    try:
        result = await ingest_file(
            file.filename or "document",
            content,
            visibility=visibility,
            role_ids=parsed_role_ids,
        )
    except (RuntimeError, ValueError) as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="文档已写入知识库")


@ChatRouter.post(
    "/knowledge/ask",
    summary="基于知识库回答并返回引用",
    response_model=ResponseSchema[dict],
)
async def ask_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiKnowledgeAskSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import ask_knowledge

    try:
        result = await ask_knowledge(auth, redis, data.query, data.limit)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识库回答成功")


@ChatRouter.get(
    "/knowledge/detail",
    summary="获取知识文档详情（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def detail_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    name: Annotated[str, Query(min_length=1, max_length=200)],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import get_document

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    try:
        result = await get_document(name)
    except ValueError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="查询知识文档成功")


@ChatRouter.put(
    "/knowledge/update",
    summary="更新知识文档（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def update_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    data: Annotated[AiKnowledgeUpdateSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import update_document

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    if data.visibility == "roles" and not data.role_ids:
        raise CustomException(msg="角色可见文档必须至少选择一个角色")
    try:
        result = await update_document(
            data.old_name,
            data.title,
            data.content,
            data.source,
            data.visibility,
            data.role_ids,
        )
    except (RuntimeError, ValueError) as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识文档已更新")


@ChatRouter.post(
    "/knowledge/reindex",
    summary="重新索引知识文档（仅管理员）",
    response_model=ResponseSchema[dict],
)
async def reindex_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    data: Annotated[AiKnowledgeReindexSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import reindex_document

    if not auth.user.is_superuser:
        raise CustomException(msg="仅超级管理员可以维护知识库")
    try:
        result = await reindex_document(data.name)
    except (RuntimeError, ValueError) as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识文档已重新索引")


@ChatRouter.post(
    "/knowledge/search",
    summary="检索知识库",
    response_model=ResponseSchema[dict],
)
async def search_knowledge_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    data: Annotated[AiKnowledgeSearchSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import search_knowledge

    try:
        result = await search_knowledge(data.query, data.limit, auth)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识库检索成功")


@ChatRouter.post(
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


@ChatRouter.post(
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


@ChatRouter.get(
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


@ChatRouter.post(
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


@ChatRouter.get(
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


@ChatRouter.get(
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
    ).scalars().all()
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


@ChatRouter.get(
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


@ChatRouter.post(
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


@ChatRouter.websocket("/ws", name="WebSocket聊天")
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

    # 跨消息循环共享的停止信号：客户端发送 stop 时 set，生成器检测到后退出
    stop_event = asyncio.Event()
    # 标记当前是否在生成中，便于 stop 校验
    is_generating = asyncio.Event()

    try:
        redis = websocket.app.state.redis
        logger.info("WebSocket连接已建立: {} - 用户: {}", websocket.client, auth.user.username or "未认证")

        chat_service = ChatService(auth, redis=redis)

        # 消息循环
        while True:
            try:
                data = await websocket.receive_text()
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
                    if is_generating.is_set():
                        stop_event.set()
                        logger.info("收到停止指令: session={}", query.session_id)
                        await websocket.send_text("[STOPPED]")
                    else:
                        await websocket.send_text("当前没有正在进行的生成任务")
                    continue

                # 对话指令
                logger.info("收到聊天查询: session_id={}", query.session_id)

                is_generating.set()
                stop_event.clear()
                # 读取用户的 AI 模型配置（每次可动态切换）
                model_config = await get_user_model_config(redis, auth.user.id)

                stream = chat_service.chat_query(
                    query=query,
                    stop_event=stop_event,
                    model_config=model_config,
                )
                try:
                    async for chunk in stream:
                        if not chunk:
                            continue
                        try:
                            await websocket.send_text(chunk)
                        except RuntimeError:
                            # 客户端已断开：通知生成器停止并关闭底层 LLM 流，避免继续消耗配额
                            logger.warning("WebSocket连接已关闭，停止发送消息")
                            return
                finally:
                    is_generating.clear()
                    stop_event.set()
                    await stream.aclose()

                # 告知前端生成结束
                try:
                    await websocket.send_text("[DONE]")
                except RuntimeError:
                    return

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


@ChatRouter.post(
    "/knowledge/eval/suite/run",
    summary="使用 Agno Eval Suite 运行 Agent 评测",
    response_model=ResponseSchema[dict],
)
async def run_eval_suite_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiEvalSuiteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import run_native_suite

    try:
        result = await run_native_suite(
            auth,
            redis,
            data.name,
            [item.model_dump() for item in data.cases],
            data.team_code,
            data.min_pass_rate,
        )
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="Agent 评测完成")
