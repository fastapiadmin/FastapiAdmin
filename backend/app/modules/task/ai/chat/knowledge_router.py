"""AI 知识库路由（文档管理、问答与检索）。"""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, File, Query, Security, UploadFile
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema
from app.core.concurrency import AI_CHAT_CONCURRENCY
from app.core.dependencies import AuthPermission, redis_getter
from app.core.exceptions import CustomException
from app.core.router_class import OperationLogRoute

from .schema import (
    AiKnowledgeAskSchema,
    AiKnowledgeDeleteSchema,
    AiKnowledgeIngestSchema,
    AiKnowledgeReindexSchema,
    AiKnowledgeSearchSchema,
    AiKnowledgeUpdateSchema,
)

router = APIRouter(route_class=OperationLogRoute)


@router.post(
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
        result = await ingest_text(data.title, data.content, data.source, data.visibility, data.role_ids)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="知识已写入")


@router.get(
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


@router.delete(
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


@router.post(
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


@router.post(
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


@router.get(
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


@router.put(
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


@router.post(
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


@router.post(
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
