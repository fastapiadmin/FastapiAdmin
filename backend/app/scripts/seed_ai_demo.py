"""本地开发用 AI 演示数据（幂等）。"""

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
    AiMcpServerModel,
    AiSkillModel,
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
            AiSkillModel,
            "ticket_triage",
            {
                "name": "工单分诊",
                "description": "判断工单类型、优先级与处理建议",
                "instructions": "先识别问题类型，再给出优先级、建议处理人和下一步动作。",
                "status": 0,
            },
        )
        await _ensure(
            db,
            AiAgentModel,
            "ops_assistant",
            {
                "name": "运维助手",
                "description": "查看服务器、任务和在线用户状态",
                "instructions": "优先调用只读工具获取真实系统数据，不要编造指标。",
                "tool_keys": ["server_status", "cron_jobs", "list_online_users"],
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
            "ticket_assistant",
            {
                "name": "工单助手",
                "description": "分析工单内容并给出分诊建议",
                "instructions": "基于工单标题和描述判断类型、优先级与建议处理人。",
                "tool_keys": ["list_tickets", "list_users"],
                "skill_codes": ["ticket_triage"],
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
            "ops_team",
            {
                "name": "运维协作团队",
                "description": "运维助手与工单助手协作处理日常问题",
                "mode": "coordinate",
                "member_codes": ["ops_assistant", "ticket_assistant"],
                "instructions": "由运维助手收集事实，工单助手给出处理建议。",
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
            AiMcpServerModel,
            "demo_mcp",
            {
                "name": "演示 MCP 服务",
                "description": "演示用 MCP 登记，未连接真实服务",
                "transport": "streamable-http",
                "command": None,
                "url": "https://mcp.example.com/mcp",
                "allowed_tools": [],
                "tool_permissions": {},
                "timeout_seconds": 10,
                "status": 0,
            },
        )
        await _ensure(
            db,
            AiWorkflowModel,
            "daily_ops",
            {
                "name": "每日运维巡检",
                "description": "依次运行运维团队并输出巡检摘要",
                "steps": [
                    {"team_code": "ops_team", "message": "检查今天的系统运行状态并给出摘要"},
                ],
                "status": 0,
            },
        )


if __name__ == "__main__":
    asyncio.run(main())
    print("AI demo data seeded")
