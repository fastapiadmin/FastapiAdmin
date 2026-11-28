from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Security, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import AuthPermission, db_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    DraftSaveSchema,
    EventOutSchema,
    FormSchemaOut,
    InstanceAbnormalSchema,
    InstanceDetailSchema,
    InstanceListItemSchema,
    InstanceQueryParam,
    PublishSchema,
    ReasonSchema,
    StartSchema,
    TaskActionSchema,
    TaskOutSchema,
    TransferSchema,
    ValidateResultSchema,
    ValidateSchema,
    VersionOutSchema,
    VersionSummarySchema,
    WorkflowCreateSchema,
    WorkflowDetailSchema,
    WorkflowListItemSchema,
    WorkflowOverviewSchema,
    WorkflowQueryParam,
    WorkflowUpdateSchema,
)
from .service import WorkflowService

WorkflowRouter = APIRouter(route_class=OperationLogRoute, prefix="/workflow", tags=["流程编排"])

P = "module_task:workflow"


def _service(auth: AuthSchema, db: AsyncSession) -> WorkflowService:
    return WorkflowService(auth, db)


# ── 定义与版本 ────────────────────────────────────────────────────────────
@WorkflowRouter.get("/page", summary="分页查询流程", response_model=ResponseSchema[PageResultSchema[WorkflowListItemSchema]])
async def get_workflow_page_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[WorkflowQueryParam, Query()],
) -> JSONResponse:
    result = await _service(auth, db).page(page.page_no, page.page_size, search)
    return SuccessResponse(data=result, msg="查询流程分页成功")


@WorkflowRouter.get("/detail/{id}", summary="查询流程详情", response_model=ResponseSchema[WorkflowDetailSchema])
async def get_workflow_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).detail(id), msg="查询流程详情成功")


@WorkflowRouter.post("/create", status_code=status.HTTP_201_CREATED, summary="创建流程", response_model=ResponseSchema[WorkflowDetailSchema])
async def create_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[WorkflowCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).create(data), msg="创建流程成功")


@WorkflowRouter.put("/update/{id}", summary="修改流程元信息", response_model=ResponseSchema[WorkflowDetailSchema])
async def update_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[WorkflowUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).update(id, data), msg="修改流程成功")


@WorkflowRouter.delete("/delete", summary="删除流程", response_model=ResponseSchema[None])
async def delete_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:delete"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await _service(auth, db).delete(ids)
    return SuccessResponse(msg="删除流程成功")


@WorkflowRouter.post("/{id}/duplicate", summary="复制流程", response_model=ResponseSchema[WorkflowDetailSchema])
async def duplicate_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).duplicate(id), msg="复制流程成功")


@WorkflowRouter.post("/{id}/draft", summary="确保草稿存在", response_model=ResponseSchema[VersionOutSchema])
async def ensure_draft_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).ensure_draft(id), msg="获取草稿成功")


@WorkflowRouter.get("/drafts/{version_id}", summary="读取草稿", response_model=ResponseSchema[VersionOutSchema])
async def get_draft_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    version_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).get_draft(version_id), msg="读取草稿成功")


@WorkflowRouter.put("/drafts/{version_id}", summary="保存草稿", response_model=ResponseSchema[VersionOutSchema])
async def save_draft_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    version_id: Annotated[int, Path(ge=1)],
    data: Annotated[DraftSaveSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).save_draft(version_id, data), msg="保存草稿成功")


@WorkflowRouter.delete("/drafts/{version_id}", summary="丢弃草稿", response_model=ResponseSchema[None])
async def discard_draft_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    version_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    await _service(auth, db).discard_draft(version_id)
    return SuccessResponse(msg="丢弃草稿成功")


@WorkflowRouter.post("/{id}/publish", summary="发布版本", response_model=ResponseSchema[WorkflowDetailSchema])
async def publish_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:publish"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[PublishSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).publish(id, data), msg="发布流程成功")


@WorkflowRouter.post("/{id}/offline", summary="下线流程", response_model=ResponseSchema[WorkflowDetailSchema])
async def offline_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:publish"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).set_online(id, False), msg="流程已下线")


@WorkflowRouter.post("/{id}/online", summary="重新上线", response_model=ResponseSchema[WorkflowDetailSchema])
async def online_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:publish"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).set_online(id, True), msg="流程已上线")


@WorkflowRouter.get("/{id}/versions", summary="版本列表", response_model=ResponseSchema[list[VersionSummarySchema]])
async def versions_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).versions(id), msg="查询版本成功")


@WorkflowRouter.get("/versions/{version_id}", summary="版本详情", response_model=ResponseSchema[VersionOutSchema])
async def version_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    version_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).version_detail(version_id), msg="查询版本详情成功")


@WorkflowRouter.post("/versions/{version_id}/clone-to-draft", summary="历史版本克隆为草稿", response_model=ResponseSchema[VersionOutSchema])
async def clone_version_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    version_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).clone_to_draft(version_id), msg="已克隆为草稿")


@WorkflowRouter.post("/validate", summary="校验流程定义", response_model=ResponseSchema[ValidateResultSchema])
async def validate_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[ValidateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db)._validate(data.definition), msg="校验完成")


# ── 发起与实例 ────────────────────────────────────────────────────────────
@WorkflowRouter.get("/available", summary="我可发起的流程", response_model=ResponseSchema[list[WorkflowListItemSchema]])
async def available_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).available(), msg="查询可发起流程成功")


@WorkflowRouter.get("/{id}/form-schema", summary="发起表单 schema", response_model=ResponseSchema[FormSchemaOut])
async def form_schema_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).form_schema(id), msg="获取表单成功")


@WorkflowRouter.post("/{id}/instances", summary="发起流程", response_model=ResponseSchema[InstanceDetailSchema])
async def start_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[StartSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).start(id, data), msg="流程已发起")


@WorkflowRouter.post("/execute/{id}", summary="发起流程（旧端点兼容）", response_model=ResponseSchema[InstanceDetailSchema])
async def execute_compat_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[dict, Body()],
) -> JSONResponse:
    payload = StartSchema(
        data=data.get("data") or data.get("context") or {},
        request_id=data.get("request_id"),
    )
    return SuccessResponse(data=await _service(auth, db).start(id, payload), msg="流程已发起")


@WorkflowRouter.get("/instances/page", summary="实例分页", response_model=ResponseSchema[PageResultSchema[InstanceListItemSchema]])
async def instances_page_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query", f"{P}:monitor"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[InstanceQueryParam, Query()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).instances_page(page.page_no, page.page_size, search),
        msg="查询实例成功",
    )


@WorkflowRouter.get("/instances/abnormal", summary="异常实例计数", response_model=ResponseSchema[InstanceAbnormalSchema])
async def abnormal_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:monitor"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).abnormal(), msg="查询异常实例成功")


@WorkflowRouter.get("/instances/{id}", summary="实例详情", response_model=ResponseSchema[InstanceDetailSchema])
async def instance_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query", f"{P}:approve", f"{P}:monitor"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).instance_detail(id), msg="查询实例详情成功")


@WorkflowRouter.get("/instances/{id}/events", summary="实例事件分页", response_model=ResponseSchema[PageResultSchema[EventOutSchema]])
async def instance_events_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query", f"{P}:approve", f"{P}:monitor"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).events_page(id, page.page_no, page.page_size),
        msg="查询事件成功",
    )


@WorkflowRouter.post("/instances/{id}/withdraw", summary="撤回实例", response_model=ResponseSchema[InstanceDetailSchema])
async def withdraw_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).withdraw(id), msg="已撤回")


@WorkflowRouter.post("/instances/{id}/cancel", summary="终止实例", response_model=ResponseSchema[InstanceDetailSchema])
async def cancel_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:manage"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[ReasonSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).cancel(id, data.reason), msg="已终止")


@WorkflowRouter.post("/instances/{id}/retry", summary="重试失败实例", response_model=ResponseSchema[InstanceDetailSchema])
async def retry_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:manage"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[ReasonSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).retry(id, data.reason), msg="已重新执行")


# ── 待办 / 已办 ──────────────────────────────────────────────────────────
@WorkflowRouter.get("/tasks/pending", summary="我的待办", response_model=ResponseSchema[PageResultSchema[TaskOutSchema]])
async def pending_tasks_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).pending_tasks(page.page_no, page.page_size),
        msg="查询待办成功",
    )


@WorkflowRouter.get("/tasks/done", summary="我处理过的", response_model=ResponseSchema[PageResultSchema[TaskOutSchema]])
async def done_tasks_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).done_tasks(page.page_no, page.page_size),
        msg="查询已办成功",
    )


@WorkflowRouter.post("/tasks/{id}/approve", summary="通过审批", response_model=ResponseSchema[InstanceDetailSchema])
async def approve_task_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[TaskActionSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).approve_task(id, data.comment), msg="已通过")


@WorkflowRouter.post("/tasks/{id}/reject", summary="拒绝审批", response_model=ResponseSchema[InstanceDetailSchema])
async def reject_task_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[TaskActionSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).reject_task(id, data.comment or ""), msg="已拒绝")


@WorkflowRouter.post("/tasks/{id}/action", summary="审批（旧端点兼容）", response_model=ResponseSchema[InstanceDetailSchema])
async def action_compat_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[dict, Body()],
) -> JSONResponse:
    service = _service(auth, db)
    if data.get("approved"):
        result = await service.approve_task(id, data.get("comment"))
    else:
        result = await service.reject_task(id, data.get("comment") or "")
    return SuccessResponse(data=result, msg="审批完成")


@WorkflowRouter.post("/tasks/{id}/transfer", summary="转交审批", response_model=ResponseSchema[TaskOutSchema])
async def transfer_task_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[TransferSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).transfer(id, data.target_user_id, data.reason),
        msg="已转交",
    )


@WorkflowRouter.get("/overview", summary="流程编排概览（兼容）", response_model=ResponseSchema[WorkflowOverviewSchema])
async def overview_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query", f"{P}:monitor"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).overview(), msg="查询概览成功")
