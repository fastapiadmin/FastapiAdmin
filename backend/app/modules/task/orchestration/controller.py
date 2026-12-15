from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Security
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import AuthPermission, db_getter
from app.core.router_class import OperationLogRoute
from app.modules.task.cronjob.node.schema import HandlerListSchema

from .schema import (
    ApprovalSignalSchema,
    DBOSWorkflowStatusSchema,
    OrchestrationApprovalRecordSchema,
    OrchestrationCreateSchema,
    OrchestrationDetailSchema,
    OrchestrationListItemSchema,
    OrchestrationQueryParam,
    OrchestrationRunRecordSchema,
    OrchestrationRunResultSchema,
    OrchestrationRunStatusSchema,
    OrchestrationStartSchema,
    OrchestrationUpdateSchema,
    PendingApprovalSchema,
)
from .service import OrchestrationService

OrchestrationRouter = APIRouter(
    route_class=OperationLogRoute, prefix="/orchestration", tags=["任务编排"]
)

P = "module_task:workflow"


def _service(auth: AuthSchema, db: AsyncSession) -> OrchestrationService:
    return OrchestrationService(auth, db)


@OrchestrationRouter.get(
    "/page",
    summary="分页查询编排",
    response_model=ResponseSchema[PageResultSchema[OrchestrationListItemSchema]],
)
async def get_page_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[OrchestrationQueryParam, Query()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).page(page.page_no, page.page_size, search),
        msg="查询编排成功",
    )


@OrchestrationRouter.get("/handlers", summary="获取可拖拽的内置任务", response_model=ResponseSchema[HandlerListSchema])
async def get_handlers_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
) -> JSONResponse:
    return SuccessResponse(
        data=HandlerListSchema.model_validate(OrchestrationService.handlers()),
        msg="获取节点库成功",
    )


@OrchestrationRouter.get(
    "/detail/{id}",
    summary="编排详情",
    response_model=ResponseSchema[OrchestrationDetailSchema],
)
async def get_detail_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).detail(id), msg="查询编排详情成功")


@OrchestrationRouter.post(
    "/create",
    summary="创建编排",
    response_model=ResponseSchema[OrchestrationDetailSchema],
)
async def create_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:create"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    data: Annotated[OrchestrationCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).create(data), msg="创建编排成功")


@OrchestrationRouter.put(
    "/update/{id}",
    summary="保存编排",
    response_model=ResponseSchema[OrchestrationDetailSchema],
)
async def update_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:update"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[OrchestrationUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).update(id, data), msg="保存编排成功")


@OrchestrationRouter.delete("/delete", summary="删除编排", response_model=ResponseSchema[None])
async def delete_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:delete"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await _service(auth, db).delete(ids)
    return SuccessResponse(msg="删除编排成功")


@OrchestrationRouter.post(
    "/run/{id}",
    summary="运行编排",
    response_model=ResponseSchema[OrchestrationRunResultSchema],
)
async def run_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).run(id), msg="编排运行完成")


@OrchestrationRouter.post(
    "/start/{id}",
    summary="异步启动编排",
    response_model=ResponseSchema[OrchestrationStartSchema],
)
async def start_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).start(id), msg="编排已启动")


@OrchestrationRouter.get(
    "/run/{run_id}",
    summary="查询异步编排运行状态",
    response_model=ResponseSchema[OrchestrationRunStatusSchema],
)
async def run_status_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    run_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await _service(auth, db).run_status(run_id), msg="查询运行状态成功")


@OrchestrationRouter.post(
    "/run/{run_id}/cancel",
    summary="取消运行中的编排",
    response_model=ResponseSchema[None],
)
async def cancel_run_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    run_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    await _service(auth, db).cancel_run(run_id)
    return SuccessResponse(msg="编排运行已取消")

@OrchestrationRouter.get(
    "/runs/{id}",
    summary="编排运行记录",
    response_model=ResponseSchema[PageResultSchema[OrchestrationRunRecordSchema]],
)
async def runs_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    id: Annotated[int, Path(ge=1)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).runs(id, page.page_no, page.page_size),
        msg="查询运行记录成功",
    )

@OrchestrationRouter.get(
    "/approvals/pending",
    summary="待审批列表",
    response_model=ResponseSchema[list[PendingApprovalSchema]],
)
async def pending_approvals_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).pending_approvals(),
        msg="查询待审批列表成功",
    )


@OrchestrationRouter.get(
    "/approvals/history",
    summary="审批记录",
    response_model=ResponseSchema[PageResultSchema[OrchestrationApprovalRecordSchema]],
)
async def approval_history_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).approval_history(page.page_no, page.page_size),
        msg="查询审批记录成功",
    )


@OrchestrationRouter.get(
    "/workflow/{workflow_id}",
    summary="获取 DBOS workflow 原生状态",
    response_model=ResponseSchema[DBOSWorkflowStatusSchema],
)
async def get_workflow_status_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:query"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    workflow_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> JSONResponse:
    return SuccessResponse(
        data=await _service(auth, db).workflow_status(workflow_id),
        msg="查询 DBOS workflow 状态成功",
    )


@OrchestrationRouter.post(
    "/workflow/{workflow_id}/cancel",
    summary="取消 DBOS workflow",
    response_model=ResponseSchema[None],
)
async def cancel_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:execute"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    workflow_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> JSONResponse:
    await _service(auth, db).cancel_workflow(workflow_id)
    return SuccessResponse(msg="DBOS workflow 已取消")


@OrchestrationRouter.post(
    "/workflow/{workflow_id}/approve",
    summary="提交人工审批 Signal",
    response_model=ResponseSchema[None],
)
async def approve_workflow_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([f"{P}:approve"]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    workflow_id: Annotated[str, Path(min_length=1, max_length=128)],
    data: Annotated[ApprovalSignalSchema, Body()],
) -> JSONResponse:
    await _service(auth, db).approve(workflow_id, data)
    return SuccessResponse(msg="审批结果已提交")
