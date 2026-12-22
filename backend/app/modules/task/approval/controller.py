from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Security
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.dependencies import AuthPermission, db_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    ApprovalCommentSchema,
    ApprovalCountSchema,
    ApprovalCreateSchema,
    ApprovalOptionsOutSchema,
    ApprovalOutSchema,
    ApprovalRejectSchema,
    ApprovalTemplateSchema,
)
from .service import ApprovalService

ApprovalRouter = APIRouter(route_class=OperationLogRoute, prefix="/approval", tags=["审批中心"])

_VIEW = "module_task:approval:view"
_MANAGE = "module_task:approval:manage"


@ApprovalRouter.get(
    "/templates",
    summary="审批模板列表",
    response_model=ResponseSchema[list[ApprovalTemplateSchema]],
)
async def get_approval_templates_controller(
    _auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
) -> JSONResponse:
    return SuccessResponse(data=ApprovalService.templates(), msg="查询审批模板成功")


@ApprovalRouter.get(
    "/options",
    summary="审批申请表单选项",
    response_model=ResponseSchema[ApprovalOptionsOutSchema],
)
async def get_approval_options_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    data = await ApprovalService(auth, db).options()
    return SuccessResponse(data=data, msg="查询审批表单选项成功")


@ApprovalRouter.get(
    "/my",
    summary="我的审批申请",
    response_model=ResponseSchema[PageResultSchema[ApprovalOutSchema]],
)
async def get_my_application_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    data = await ApprovalService(auth, db).list_my(page.page_no, page.page_size)
    return SuccessResponse(data=data, msg="查询我的审批申请成功")


@ApprovalRouter.get(
    "/pending",
    summary="待我审批",
    response_model=ResponseSchema[PageResultSchema[ApprovalOutSchema]],
)
async def get_pending_approval_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    data = await ApprovalService(auth, db).list_pending(page.page_no, page.page_size)
    return SuccessResponse(data=data, msg="查询待我审批成功")


@ApprovalRouter.get(
    "/handled",
    summary="我已处理的审批",
    response_model=ResponseSchema[PageResultSchema[ApprovalOutSchema]],
)
async def get_handled_approval_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    data = await ApprovalService(auth, db).list_handled(page.page_no, page.page_size)
    return SuccessResponse(data=data, msg="查询我已处理的审批成功")


@ApprovalRouter.get(
    "/all",
    summary="全部审批申请",
    response_model=ResponseSchema[PageResultSchema[ApprovalOutSchema]],
)
async def get_all_application_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
    page: Annotated[PaginationQueryParam, Depends()],
) -> JSONResponse:
    data = await ApprovalService(auth, db).list_all(page.page_no, page.page_size)
    return SuccessResponse(data=data, msg="查询全部审批申请成功")


@ApprovalRouter.get(
    "/count",
    summary="待我审批数量",
    response_model=ResponseSchema[ApprovalCountSchema],
)
async def get_pending_approval_count_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    data = await ApprovalService(auth, db).pending_count()
    return SuccessResponse(data=data, msg="查询待我审批数量成功")


@ApprovalRouter.get(
    "/detail/{request_id}",
    summary="审批申请详情",
    response_model=ResponseSchema[ApprovalOutSchema],
)
async def get_approval_detail_controller(
    request_id: Annotated[int, Path(ge=1)],
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    data = await ApprovalService(auth, db).detail(request_id)
    return SuccessResponse(data=data, msg="查询审批申请详情成功")


@ApprovalRouter.post(
    "/create",
    summary="提交审批申请",
    response_model=ResponseSchema[ApprovalOutSchema],
)
async def create_approval_application_controller(
    data: ApprovalCreateSchema,
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await ApprovalService(auth, db).submit(data.template_code, data.payload)
    return SuccessResponse(data=result, msg="提交审批申请成功")


@ApprovalRouter.post(
    "/approve/{request_id}",
    summary="通过当前审批步骤",
    response_model=ResponseSchema[ApprovalOutSchema],
)
async def approve_application_controller(
    request_id: Annotated[int, Path(ge=1)],
    data: ApprovalCommentSchema,
    request: Request,
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await ApprovalService(auth, db, request.app.state.redis).approve(request_id, data.comment)
    return SuccessResponse(data=result, msg="审批通过成功")


@ApprovalRouter.post(
    "/reject/{request_id}",
    summary="驳回当前审批步骤",
    response_model=ResponseSchema[ApprovalOutSchema],
)
async def reject_application_controller(
    request_id: Annotated[int, Path(ge=1)],
    data: ApprovalRejectSchema,
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await ApprovalService(auth, db).reject(request_id, data.comment)
    return SuccessResponse(data=result, msg="审批驳回成功")


@ApprovalRouter.post(
    "/cancel/{request_id}",
    summary="撤回审批申请",
    response_model=ResponseSchema[ApprovalOutSchema],
)
async def cancel_application_controller(
    request_id: Annotated[int, Path(ge=1)],
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await ApprovalService(auth, db).cancel(request_id)
    return SuccessResponse(data=result, msg="撤回审批申请成功")


@ApprovalRouter.post(
    "/retry/{request_id}",
    summary="重试失败的审批执行",
    response_model=ResponseSchema[ApprovalOutSchema],
)
async def retry_application_controller(
    request_id: Annotated[int, Path(ge=1)],
    request: Request,
    auth: Annotated[AuthSchema, Security(AuthPermission([_MANAGE]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    result = await ApprovalService(auth, db, request.app.state.redis).retry(request_id)
    return SuccessResponse(data=result, msg="重试审批执行成功")


@ApprovalRouter.get(
    "/download/{request_id}",
    summary="下载已通过的导出文件",
    response_class=FileResponse,
)
async def download_approval_export_controller(
    request_id: Annotated[int, Path(ge=1)],
    auth: Annotated[AuthSchema, Security(AuthPermission([_VIEW]))],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> FileResponse:
    path = await ApprovalService(auth, db).download_export(request_id)
    return FileResponse(
        path,
        filename=f"用户导出_{request_id}.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
