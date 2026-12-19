"""项目内部 AI 工作台示例数据（幂等）。"""

from __future__ import annotations

import asyncio

from sqlalchemy import select

from app.core.database import async_db_session
from app.modules.system.dept.model import DeptModel  # noqa: F401  # 注册关系
from app.modules.system.menu.model import MenuModel  # noqa: F401  # 注册关系
from app.modules.system.position.model import PositionModel  # noqa: F401  # 注册关系
from app.modules.system.role.model import RoleModel  # noqa: F401  # 注册关系
from app.modules.system.user.model import UserModel  # noqa: F401  # 注册关系
from app.modules.task.ai.management.model import (
    AiAgentModel,
    AiTeamModel,
    AiWorkflowModel,
)


async def _ensure(db, model, code: str, values: dict) -> None:
    exists = (
        await db.execute(select(model).where(model.code == code, model.is_deleted.is_(False)))
    ).scalar_one_or_none()
    if exists is None:
        db.add(model(code=code, created_id=1, **values))


async def main() -> None:
    async with async_db_session() as db, db.begin():
        await _ensure(
            db,
            AiAgentModel,
            "project_dev_assistant",
            {
                "name": "项目开发助手",
                "description": "围绕 FastapiAdmin 项目结构、模块开发、权限菜单和数据库迁移提供建议",
                "instructions": (
                    "你是 FastapiAdmin 项目开发助手。围绕项目内部代码和约定工作，"
                    "优先依据仓库结构、模块边界、权限菜单、数据模型和测试要求回答。"
                    "需要系统数据时先调用只读工具；不确定的接口或字段先说明依据。"
                    "涉及迁移、权限、部署或生产写操作时先说明影响并请求确认。"
                ),
                "tool_keys": [
                    "list_users",
                    "list_roles",
                    "list_menus",
                    "list_workflows",
                    "list_dict_types",
                    "search_knowledge",
                    "query_metric",
                ],
                "skill_codes": [],
                "mcp_server_codes": [],
                "visibility": "public",
                "role_ids": [],
                "dept_id": None,
                "status": 0,
            },
        )
        await _ensure(
            db,
            AiAgentModel,
            "project_ops_assistant",
            {
                "name": "项目运维助手",
                "description": "排查服务器、DBOS 调度、任务日志、缓存和流程运行状态",
                "instructions": (
                    "你是 FastapiAdmin 项目运维助手。先查证据再给结论，"
                    "优先检查 DBOS 队列和调度、服务器、PostgreSQL、Redis、任务日志与流程运行状态。"
                    "不编造未查询到的指标；生产操作、重启、清理和权限变更必须先确认。"
                ),
                "tool_keys": [
                    "server_status",
                    "cron_jobs",
                    "list_job_logs",
                    "list_online_users",
                    "redis_keys",
                    "list_workflows",
                    "search_knowledge",
                    "query_metric",
                ],
                "skill_codes": [],
                "mcp_server_codes": [],
                "visibility": "public",
                "role_ids": [],
                "dept_id": None,
                "status": 0,
            },
        )
        await _ensure(
            db,
            AiTeamModel,
            "project_internal_team",
            {
                "name": "项目内部协作团队",
                "description": "项目开发助手与项目运维助手协作处理内部任务",
                "mode": "coordinate",
                "member_codes": ["project_dev_assistant", "project_ops_assistant"],
                "instructions": (
                    "这是一个 FastapiAdmin 项目内部协作团队。先判断任务属于开发、运维还是流程自动化，"
                    "再由对应成员处理；涉及生产影响时先说明风险并请求确认。"
                ),
                "dept_id": None,
                "max_iterations": 8,
                "enable_planning": False,
                "enable_reflection": False,
                "max_reflections": 2,
                "status": 0,
            },
        )
        await _ensure(
            db,
            AiWorkflowModel,
            "project_internal_check",
            {
                "name": "项目内部巡检",
                "description": "由项目内部协作团队执行一次项目运行状态检查",
                "steps": [
                    {
                        "team_code": "project_internal_team",
                        "message": "请检查 FastapiAdmin 当前项目运行状态，汇总 DBOS、调度、服务器、缓存和流程异常，并给出最小处理建议。",
                    }
                ],
                "status": 0,
            },
        )


if __name__ == "__main__":
    asyncio.run(main())
    print("AI workbench example data seeded")
