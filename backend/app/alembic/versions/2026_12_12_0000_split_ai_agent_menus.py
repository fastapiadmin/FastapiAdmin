"""拆分 AI 智能体中心菜单

Revision ID: e8f9a0b1c2d3
Revises: b2c3d4e5f6a7
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "e8f9a0b1c2d3"
down_revision: str | None = "b2c3d4e5f6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _insert_menu(bind, menu, task_parent, *, uuid, name, icon, route_name, route_path, component_path, permission, order):
    exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
    if exists:
        return exists
    bind.execute(
        menu.insert().values(
            uuid=uuid,
            name=name,
            type=2,
            order=order,
            permission=permission,
            icon=icon,
            route_name=route_name,
            route_path=route_path,
            component_path=component_path,
            title=name,
            parent_id=task_parent,
            is_deleted=False,
            created_time=datetime.now(UTC),
            updated_time=datetime.now(UTC),
            status=0,
            scope="web",
            hidden=False,
            keep_alive=True,
            always_show=False,
            affix=False,
            is_iframe=False,
            is_hide_tab=False,
            show_badge=False,
            description="AI 能力配置",
        )
    )
    return bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    order_column = bind.dialect.identifier_preparer.quote("order")
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    task_parent = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE route_name = 'Task' AND type = 1 LIMIT 1")
    ).scalar()
    if task_parent is None:
        return
    # 原来的 AI 智能体中心就是“智能体”页面
    bind.execute(
        sa.text(
            f"UPDATE sys_menu SET name='智能体', title='智能体', {order_column}=31 "
            "WHERE route_name='AiAgentCenter'"
        )
    )
    entries = [
        ("ai-team-menu", "智能团队", "ri:team-line", "AiTeamCenter", "ai/team", "module_task/ai/team/index", "module_task:ai:team:query", 32),
        ("ai-skill-menu", "技能", "ri:magic-line", "AiSkillCenter", "ai/skill", "module_task/ai/skill/index", "module_task:ai:skill:query", 33),
        ("ai-mcp-menu", "MCP 服务", "ri:plug-line", "AiMcpCenter", "ai/mcp", "module_task/ai/mcp/index", "module_task:ai:mcp:query", 34),
    ]
    for item in entries:
        _insert_menu(bind, menu, task_parent, uuid=item[0], name=item[1], icon=item[2], route_name=item[3], route_path=item[4], component_path=item[5], permission=item[6], order=item[7])
    # 每个新菜单补自己的按钮权限，保证单独授权后可用
    for menu_uuid, prefix, buttons in (
        ("ai-team-menu", "team", ("query", "create", "update", "delete", "run")),
        ("ai-skill-menu", "skill", ("query", "create", "update", "delete")),
        ("ai-mcp-menu", "mcp", ("query", "create", "update", "delete")),
    ):
        menu_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid=:uuid"), {"uuid": menu_uuid}).scalar()
        if not menu_id:
            continue
        for action in buttons:
            uuid = f"ai-{prefix}-page-{action}"
            exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid=:uuid"), {"uuid": uuid}).scalar()
            if exists:
                continue
            bind.execute(
                menu.insert().values(
                    uuid=uuid,
                    name=f"{prefix}:{action}",
                    type=3,
                    order=999,
                    permission=f"module_task:ai:{prefix}:{action}",
                    parent_id=menu_id,
                    is_deleted=False,
                    created_time=datetime.now(UTC),
                    updated_time=datetime.now(UTC),
                    status=0,
                    scope="web",
                    hidden=False,
                    keep_alive=True,
                    always_show=False,
                    affix=False,
                    is_iframe=False,
                    is_hide_tab=False,
                    show_badge=False,
                )
            )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM sys_menu WHERE uuid LIKE 'ai-team-menu%' OR uuid LIKE 'ai-skill-menu%' OR uuid LIKE 'ai-mcp-menu%'"))
    bind.execute(sa.text("UPDATE sys_menu SET name='AI 智能体中心', title='AI 智能体中心' WHERE route_name='AiAgentCenter'"))
