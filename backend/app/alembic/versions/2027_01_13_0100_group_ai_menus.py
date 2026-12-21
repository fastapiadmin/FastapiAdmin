"""将 AI 工作台改为目录并收拢 AI 子菜单

Revision ID: f4d5e6a7b8c9
Revises: 9c7e6a5b4d3f
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "f4d5e6a7b8c9"
down_revision: str | None = "9c7e6a5b4d3f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_CHILD_UUID = "0be7d9e7-6a2e-4e2e-9a0e-4f3e5f01a8c1"
_AI_CHILDREN = (
    ("Memory", "AI 会话记录", "memory", 2),
    ("AiAgentCenter", "智能体", "agent", 3),
    ("AiTeamCenter", "智能团队", "team", 4),
    ("AiSkillCenter", "技能", "skill", 5),
    ("AiMcpCenter", "MCP 服务", "mcp", 6),
    ("AiWorkflowCenter", "AI 工作流", "workflow", 7),
    ("AiRunLog", "AI 运行记录", "run", 8),
)


def _tables(bind):
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menus = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    return menu, role_menus


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu, role_menus = _tables(bind)
    group_id = bind.execute(sa.select(menu.c.id).where(menu.c.route_name == "Chat")).scalar()
    if not group_id:
        return
    group_id = int(group_id)
    child_id = bind.execute(sa.select(menu.c.id).where(menu.c.uuid == _CHILD_UUID)).scalar()

    if not child_id:
        chat_row = bind.execute(sa.select(menu).where(menu.c.id == group_id)).mappings().one()
        child_values = dict(chat_row)
        child_values.pop("id", None)
        child_values.update(
            uuid=_CHILD_UUID,
            name="AI 对话",
            title="AI 对话",
            route_path="chat",
            order=1,
            icon="ri:message-2-line",
            redirect=None,
            hidden=False,
            always_show=False,
            created_time=sa.func.now(),
            updated_time=sa.func.now(),
        )
        bind.execute(menu.insert().values(**child_values))
        child_id = bind.execute(sa.select(menu.c.id).where(menu.c.uuid == _CHILD_UUID)).scalar_one()
        # 原“AI 工作台”的菜单授权需要平移到新的“AI 对话”子页
        role_ids = bind.execute(sa.select(role_menus.c.role_id).where(role_menus.c.menu_id == group_id)).scalars().all()
        for role_id in role_ids:
            bind.execute(role_menus.insert().values(role_id=role_id, menu_id=child_id))
    child_id = int(child_id)

    bind.execute(
        menu.update()
        .where(menu.c.id == group_id)
        .values(
            name="AI 工作台",
            title="AI 工作台",
            type=1,
            order=5,
            icon="ri:sparkling-2-line",
            route_name="AiWorkbench",
            route_path="/ai",
            component_path=None,
            redirect="/ai/chat",
            access_permission=None,
            always_show=True,
            hidden=False,
            description="AI 能力统一入口：对话、会话记录、智能体、团队、技能、MCP、工作流与运行记录",
            updated_time=sa.func.now(),
        )
    )
    bind.execute(
        menu.update()
        .where(menu.c.id == child_id)
        .values(parent_id=group_id, route_name="Chat", updated_time=sa.func.now())
    )
    bind.execute(
        menu.update()
        .where(menu.c.parent_id == group_id, menu.c.type == 3)
        .values(parent_id=child_id, updated_time=sa.func.now())
    )
    for route_name, title, suffix, order in _AI_CHILDREN:
        bind.execute(
            menu.update()
            .where(menu.c.route_name == route_name)
            .values(
                name=title,
                title=title,
                parent_id=group_id,
                route_path=suffix,
                order=order,
                hidden=False,
                always_show=False,
                updated_time=sa.func.now(),
            )
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu, role_menus = _tables(bind)
    group_id = bind.execute(sa.select(menu.c.id).where(menu.c.route_name == "AiWorkbench")).scalar()
    if not group_id:
        return
    group_id = int(group_id)
    child_id = bind.execute(sa.select(menu.c.id).where(menu.c.uuid == _CHILD_UUID)).scalar()
    if child_id:
        child_id = int(child_id)
        bind.execute(
            menu.update()
            .where(menu.c.parent_id == child_id, menu.c.type == 3)
            .values(parent_id=group_id, updated_time=sa.func.now())
        )
        bind.execute(role_menus.delete().where(role_menus.c.menu_id == child_id))

    children = {
        "Memory": ("ai/memory", 3, "AI 会话记录"),
        "AiAgentCenter": ("ai/agent", 5, "智能体"),
        "AiTeamCenter": ("ai/team", 6, "智能团队"),
        "AiSkillCenter": ("ai/skill", 7, "技能"),
        "AiMcpCenter": ("ai/mcp", 8, "MCP 服务"),
        "AiWorkflowCenter": ("ai/workflow", 38, "AI工作流"),
        "AiRunLog": ("ai/run", 39, "AI 运行记录"),
    }
    for route_name, (path, order, title) in children.items():
        bind.execute(
            menu.update()
            .where(menu.c.route_name == route_name)
            .values(
                name=title,
                title=title,
                parent_id=None,
                route_path=path,
                order=order,
                hidden=True,
                always_show=False,
                updated_time=sa.func.now(),
            )
        )
    bind.execute(
        menu.update()
        .where(menu.c.id == group_id)
        .values(
            name="AI 工作台",
            title="AI 工作台",
            type=2,
            icon="ri:message-2-line",
            route_name="Chat",
            route_path="ai/chat",
            component_path="module_ai/chat/index",
            redirect=None,
            access_permission="module_task:ai:chat:view",
            always_show=False,
            hidden=False,
            description="项目内部 AI 工作台：对话、项目工具、任务与自动化入口",
            updated_time=sa.func.now(),
        )
    )
    if child_id:
        bind.execute(menu.delete().where(menu.c.id == child_id))
