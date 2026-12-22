"""AI 模型配置路由。"""

from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Path, Security, status
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema
from app.core.concurrency import AI_CHAT_CONCURRENCY
from app.core.dependencies import AuthPermission, redis_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    AiModelConfigListResponse,
    AiModelConfigSchema,
    AiModelConfigUpdateSchema,
    AiModelOptionSchema,
    AiModelProbeSchema,
    AiModelTestResultSchema,
    AiModelTestSchema,
    AiReadinessSchema,
)
from .service import (
    AiModelConfigService,
    probe_available_models,
    probe_model_connection,
    resolve_probe_api_key,
)

router = APIRouter(route_class=OperationLogRoute)


@router.get("/readiness", summary="获取本地 AI 配置状态", response_model=ResponseSchema[AiReadinessSchema])
async def ai_readiness_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    result = await AiModelConfigService(auth, redis).readiness()
    return SuccessResponse(data=result.model_dump(), msg="获取本地 AI 配置状态成功")


@router.get("/model", summary="获取 AI 模型配置列表", response_model=ResponseSchema[AiModelConfigListResponse])
async def list_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    result = await service.list_configs()
    return SuccessResponse(data=result, msg="获取模型配置列表成功")


@router.post("/model", status_code=status.HTTP_201_CREATED, summary="新增一个 AI 模型配置", response_model=ResponseSchema[dict[str, Any]])
async def create_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    data: Annotated[AiModelConfigSchema, Body(description="模型配置参数")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    result = await service.create(data)
    return SuccessResponse(data=result, msg="模型配置已新增")


@router.put("/model/{config_id}", summary="更新指定 ID 的 AI 模型配置", response_model=ResponseSchema[dict[str, Any]])
async def update_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    config_id: Annotated[str, Path(description="配置项 ID")],
    data: Annotated[AiModelConfigUpdateSchema, Body(description="模型配置参数；api_key 留空表示不修改")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    result = await service.update(config_id, data)
    return SuccessResponse(data=result, msg="模型配置已更新")


@router.delete("/model/{config_id}", summary="删除指定 ID 的 AI 模型配置", response_model=ResponseSchema[None])
async def delete_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    config_id: Annotated[str, Path(description="配置项 ID")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    await service.delete(config_id)
    return SuccessResponse(data=None, msg="模型配置已删除")


@router.post("/model/{config_id}/activate", summary="切换激活的 AI 模型配置", response_model=ResponseSchema[None])
async def activate_model_config_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    config_id: Annotated[str, Path(description="配置项 ID；传 __default__ 使用系统默认")],
) -> JSONResponse:
    service = AiModelConfigService(auth, redis)
    await service.set_active(config_id)
    return SuccessResponse(data=None, msg="已切换模型")


@router.post(
    "/model/available",
    summary="拉取接口可用模型列表（按填写中的接口与密钥，不落库）",
    response_model=ResponseSchema[list[AiModelOptionSchema]],
)
async def list_available_models_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    data: Annotated[AiModelProbeSchema, Body(description="接口地址与密钥，或已保存配置 ID")],
) -> JSONResponse:
    api_key = await resolve_probe_api_key(
        redis, auth.user.id, api_key=data.api_key, config_id=data.config_id
    )
    result = await probe_available_models(data.base_url, api_key)
    return SuccessResponse(data=result, msg="拉取模型列表成功")


@router.post(
    "/model/test",
    summary="测试 AI 接口连通性（按填写中的参数探测，不落库）",
    response_model=ResponseSchema[AiModelTestResultSchema],
)
async def test_model_connection_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:update"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    data: Annotated[AiModelTestSchema, Body(description="接口地址、密钥与模型 ID，或已保存配置 ID")],
) -> JSONResponse:
    api_key = await resolve_probe_api_key(
        redis, auth.user.id, api_key=data.api_key, config_id=data.config_id
    )
    result = await probe_model_connection(data.base_url, api_key, data.model_id)
    return SuccessResponse(data=result, msg="连通性测试通过")
