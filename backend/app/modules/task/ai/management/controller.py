"""AI 智能体中心接口。"""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Path, Query, Security, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema, PageResultSchema, PaginationQueryParam
from app.core.concurrency import AI_CHAT_CONCURRENCY
from app.core.dependencies import AuthPermission, db_getter, redis_getter
from app.core.router_class import OperationLogRoute

from .schema import (
    AiAgentCreateSchema,
    AiAgentOutSchema,
    AiAgentQueryParam,
    AiAgentUpdateSchema,
    AiDeptOptionSchema,
    AiMcpCreateSchema,
    AiMcpOutSchema,
    AiMcpQueryParam,
    AiMcpUpdateSchema,
    AiSkillCreateSchema,
    AiSkillOutSchema,
    AiSkillQueryParam,
    AiSkillUpdateSchema,
    AiTeamCreateSchema,
    AiTeamOutSchema,
    AiTeamQueryParam,
    AiTeamRunSchema,
    AiTeamUpdateSchema,
    AiToolOptionSchema,
    AiWorkflowCreateSchema,
    AiWorkflowOutSchema,
    AiWorkflowQueryParam,
    AiWorkflowResumeSchema,
    AiWorkflowRunOutSchema,
    AiWorkflowRunQueryParam,
    AiWorkflowUpdateSchema,
)
from .service import AiAgentService, AiMcpService, AiSkillService, AiTeamService, AiWorkflowService

AiManagementRouter = APIRouter(route_class=OperationLogRoute, prefix="/ai/management", tags=["AI 智能体中心"])

DB = Annotated[AsyncSession, Depends(db_getter)]


# ── 智能体 ──────────────────────────────────────────────────────────
@AiManagementRouter.get("/agents", summary="查询智能体", response_model=ResponseSchema[PageResultSchema[AiAgentOutSchema]])
async def list_agents(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:agent:query"]))],
    db: DB,
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[AiAgentQueryParam, Query()],
) -> JSONResponse:
    data = await AiAgentService(auth, db).page(page.page_no, page.page_size, search, page.order_by)
    return SuccessResponse(data=data, msg="查询智能体成功")


@AiManagementRouter.post("/agents", status_code=status.HTTP_201_CREATED, summary="新增智能体", response_model=ResponseSchema[AiAgentOutSchema])
async def create_agent(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:agent:create"]))],
    db: DB,
    data: Annotated[AiAgentCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiAgentService(auth, db).create(data), msg="创建智能体成功")


@AiManagementRouter.put("/agents/{id}", summary="更新智能体", response_model=ResponseSchema[AiAgentOutSchema])
async def update_agent(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:agent:update"]))],
    db: DB,
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiAgentUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiAgentService(auth, db).update(id, data), msg="更新智能体成功")


@AiManagementRouter.delete("/agents", summary="删除智能体", response_model=ResponseSchema[None])
async def delete_agents(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:agent:delete"]))],
    db: DB,
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await AiAgentService(auth, db).delete(ids)
    return SuccessResponse(msg="删除智能体成功")


# ── 智能团队 ────────────────────────────────────────────────────────
@AiManagementRouter.get("/teams", summary="查询智能团队", response_model=ResponseSchema[PageResultSchema[AiTeamOutSchema]])
async def list_teams(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:team:query"]))],
    db: DB,
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[AiTeamQueryParam, Query()],
) -> JSONResponse:
    data = await AiTeamService(auth, db).page(page.page_no, page.page_size, search, page.order_by)
    return SuccessResponse(data=data, msg="查询智能团队成功")


@AiManagementRouter.post("/teams", status_code=status.HTTP_201_CREATED, summary="新增智能团队", response_model=ResponseSchema[AiTeamOutSchema])
async def create_team(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:team:create"]))],
    db: DB,
    data: Annotated[AiTeamCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiTeamService(auth, db).create(data), msg="创建智能团队成功")


@AiManagementRouter.put("/teams/{id}", summary="更新智能团队", response_model=ResponseSchema[AiTeamOutSchema])
async def update_team(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:team:update"]))],
    db: DB,
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiTeamUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiTeamService(auth, db).update(id, data), msg="更新智能团队成功")


@AiManagementRouter.delete("/teams", summary="删除智能团队", response_model=ResponseSchema[None])
async def delete_teams(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:team:delete"]))],
    db: DB,
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await AiTeamService(auth, db).delete(ids)
    return SuccessResponse(msg="删除智能团队成功")


@AiManagementRouter.post("/teams/{id}/run", summary="运行智能团队", response_model=ResponseSchema[dict])
async def run_team(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:team:run"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    db: DB,
    redis: Annotated[object, Depends(redis_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiTeamRunSchema, Body()],
) -> JSONResponse:
    result = await AiTeamService(auth, db).run(id, data.message, data.session_id, redis)
    return SuccessResponse(data=result, msg="智能团队运行完成")


# ── MCP 服务 ─────────────────────────────────────────────────────────
@AiManagementRouter.get("/mcp", summary="查询 MCP 服务", response_model=ResponseSchema[PageResultSchema[AiMcpOutSchema]])
async def list_mcp(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:mcp:query"]))],
    db: DB,
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[AiMcpQueryParam, Query()],
) -> JSONResponse:
    data = await AiMcpService(auth, db).page(page.page_no, page.page_size, search, page.order_by)
    return SuccessResponse(data=data, msg="查询 MCP 服务成功")


@AiManagementRouter.post("/mcp", status_code=status.HTTP_201_CREATED, summary="新增 MCP 服务", response_model=ResponseSchema[AiMcpOutSchema])
async def create_mcp(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:mcp:create"]))],
    db: DB,
    data: Annotated[AiMcpCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiMcpService(auth, db).create(data), msg="创建 MCP 服务成功")


@AiManagementRouter.put("/mcp/{id}", summary="更新 MCP 服务", response_model=ResponseSchema[AiMcpOutSchema])
async def update_mcp(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:mcp:update"]))],
    db: DB,
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiMcpUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiMcpService(auth, db).update(id, data), msg="更新 MCP 服务成功")


@AiManagementRouter.delete("/mcp", summary="删除 MCP 服务", response_model=ResponseSchema[None])
async def delete_mcp(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:mcp:delete"]))],
    db: DB,
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await AiMcpService(auth, db).delete(ids)
    return SuccessResponse(msg="删除 MCP 服务成功")


@AiManagementRouter.get("/mcp/stats", summary="MCP 调用统计", response_model=ResponseSchema[dict])
async def mcp_stats(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:mcp:query"]))],
    db: DB,
    days: Annotated[int, Query(ge=1, le=90)] = 7,
) -> JSONResponse:
    return SuccessResponse(data=await AiMcpService(auth, db).stats(days), msg="查询 MCP 调用统计成功")


@AiManagementRouter.post("/mcp/{id}/test", summary="测试 MCP 连接", response_model=ResponseSchema[dict])
async def test_mcp(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:mcp:query"]))],
    db: DB,
    id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    return SuccessResponse(data=await AiMcpService(auth, db).test_connection(id), msg="MCP 连接测试完成")


# ── 技能 ────────────────────────────────────────────────────────────
@AiManagementRouter.get("/skills", summary="查询技能", response_model=ResponseSchema[PageResultSchema[AiSkillOutSchema]])
async def list_skills(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:skill:query"]))],
    db: DB,
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[AiSkillQueryParam, Query()],
) -> JSONResponse:
    data = await AiSkillService(auth, db).page(page.page_no, page.page_size, search, page.order_by)
    return SuccessResponse(data=data, msg="查询技能成功")


@AiManagementRouter.post("/skills", status_code=status.HTTP_201_CREATED, summary="新增技能", response_model=ResponseSchema[AiSkillOutSchema])
async def create_skill(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:skill:create"]))],
    db: DB,
    data: Annotated[AiSkillCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiSkillService(auth, db).create(data), msg="创建技能成功")


@AiManagementRouter.put("/skills/{id}", summary="更新技能", response_model=ResponseSchema[AiSkillOutSchema])
async def update_skill(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:skill:update"]))],
    db: DB,
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiSkillUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiSkillService(auth, db).update(id, data), msg="更新技能成功")


@AiManagementRouter.delete("/skills", summary="删除技能", response_model=ResponseSchema[None])
async def delete_skills(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:skill:delete"]))],
    db: DB,
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await AiSkillService(auth, db).delete(ids)
    return SuccessResponse(msg="删除技能成功")


@AiManagementRouter.get("/departments", summary="查询部门选项", response_model=ResponseSchema[list[AiDeptOptionSchema]])
async def list_departments(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:agent:query"]))],
    db: DB,
) -> JSONResponse:
    from sqlalchemy import select

    from app.modules.system.dept.model import DeptModel

    rows = (
        await db.execute(
            select(DeptModel).where(DeptModel.is_deleted.is_(False)).order_by(DeptModel.order.asc(), DeptModel.id.asc())
        )
    ).scalars().all()
    by_id = {row.id: row for row in rows}
    items: list[AiDeptOptionSchema] = []
    for row in rows:
        parts = [row.name]
        parent_id = row.parent_id
        seen = {row.id}
        while parent_id and parent_id in by_id and parent_id not in seen:
            seen.add(parent_id)
            parent = by_id[parent_id]
            parts.append(parent.name)
            parent_id = parent.parent_id
        items.append(AiDeptOptionSchema(value=row.id, label=" / ".join(reversed(parts))))
    return SuccessResponse(data=items, msg="查询部门选项成功")


@AiManagementRouter.get("/tools", summary="查询可用只读工具", response_model=ResponseSchema[list[AiToolOptionSchema]])
async def list_tools(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:agent:query"]))],
    redis: Annotated[object, Depends(redis_getter)],
) -> JSONResponse:
    from app.modules.task.ai.tools.registry import build_readonly_tools

    tools = [AiToolOptionSchema(name=item.name, description=item.description) for item in build_readonly_tools(auth, redis)]
    return SuccessResponse(data=tools, msg="查询工具成功")


# ── AI Workflow ────────────────────────────────────────────────────
@AiManagementRouter.get("/workflows", summary="查询 AI Workflow", response_model=ResponseSchema[PageResultSchema[AiWorkflowOutSchema]])
async def list_workflows(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:query"]))],
    db: DB,
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[AiWorkflowQueryParam, Query()],
) -> JSONResponse:
    return SuccessResponse(data=await AiWorkflowService(auth, db).page(page.page_no, page.page_size, search, page.order_by), msg="查询 AI Workflow 成功")


@AiManagementRouter.post("/workflows", status_code=status.HTTP_201_CREATED, summary="新增 AI Workflow", response_model=ResponseSchema[AiWorkflowOutSchema])
async def create_workflow(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:create"]))],
    db: DB,
    data: Annotated[AiWorkflowCreateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiWorkflowService(auth, db).create(data), msg="创建 AI Workflow 成功")


@AiManagementRouter.put("/workflows/{id}", summary="更新 AI Workflow", response_model=ResponseSchema[AiWorkflowOutSchema])
async def update_workflow(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:update"]))],
    db: DB,
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiWorkflowUpdateSchema, Body()],
) -> JSONResponse:
    return SuccessResponse(data=await AiWorkflowService(auth, db).update(id, data), msg="更新 AI Workflow 成功")


@AiManagementRouter.delete("/workflows", summary="删除 AI Workflow", response_model=ResponseSchema[None])
async def delete_workflows(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:delete"]))],
    db: DB,
    ids: Annotated[list[int], Body()],
) -> JSONResponse:
    await AiWorkflowService(auth, db).delete(ids)
    return SuccessResponse(msg="删除 AI Workflow 成功")


@AiManagementRouter.post("/workflows/{id}/run", summary="试运行 AI Workflow", response_model=ResponseSchema[dict])
async def run_workflow(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:run"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    db: DB,
    redis: Annotated[object, Depends(redis_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiTeamRunSchema, Body()],
) -> JSONResponse:
    result = await AiWorkflowService(auth, db).run(id, data.message, data.session_id, redis)
    return SuccessResponse(data=result, msg="AI Workflow 运行完成")


@AiManagementRouter.get("/workflow-runs", summary="查询 AI Workflow 运行记录", response_model=ResponseSchema[PageResultSchema[AiWorkflowRunOutSchema]])
async def list_workflow_runs(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:query"]))],
    db: DB,
    page: Annotated[PaginationQueryParam, Depends()],
    search: Annotated[AiWorkflowRunQueryParam, Query()],
) -> JSONResponse:
    data = await AiWorkflowService(auth, db).page_runs(page.page_no, page.page_size, search, page.order_by)
    return SuccessResponse(data=data, msg="查询 AI Workflow 运行记录成功")


@AiManagementRouter.post("/workflows/{id}/resume", summary="确认并恢复 AI Workflow", response_model=ResponseSchema[dict])
async def resume_workflow(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:workflow:run"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    db: DB,
    redis: Annotated[object, Depends(redis_getter)],
    id: Annotated[int, Path(ge=1)],
    data: Annotated[AiWorkflowResumeSchema, Body()],
) -> JSONResponse:
    result = await AiWorkflowService(auth, db).resume(
        id, data.run_id, data.session_id, data.step_id, data.confirmed, redis
    )
    return SuccessResponse(data=result, msg="AI Workflow 已恢复")
