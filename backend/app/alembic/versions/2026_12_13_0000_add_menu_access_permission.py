"""新增菜单页面访问权限并回填 AI 四页

Revision ID: a7b8c9d0e1f2
Revises: e8f9a0b1c2d3
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "a7b8c9d0e1f2"
down_revision: str | None = "e8f9a0b1c2d3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

AI_PAGES = (
    ("AiAgentCenter", "module_task:ai:agent"),
    ("AiTeamCenter", "module_task:ai:team"),
    ("AiSkillCenter", "module_task:ai:skill"),
    ("AiMcpCenter", "module_task:ai:mcp"),
)


def _insert_button(bind, menu, parent_id, *, uuid, name, permission, order):
    exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
    if exists:
        return int(exists)
    bind.execute(
        menu.insert().values(
            uuid=uuid,
            name=name,
            type=3,
            order=order,
            permission=permission,
            parent_id=parent_id,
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
    return int(bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar())


def _ensure_role_button(bind, menu_id: int, button_id: int) -> None:
    bind.execute(
        sa.text(
            "INSERT INTO sys_role_menus (role_id, menu_id) "
            "SELECT rm.role_id, :button_id FROM sys_role_menus rm "
            "WHERE rm.menu_id = :menu_id "
            "AND NOT EXISTS (SELECT 1 FROM sys_role_menus x WHERE x.role_id = rm.role_id AND x.menu_id = :button_id)"
        ),
        {"menu_id": menu_id, "button_id": button_id},
    )


def upgrade() -> None:
    if context.is_offline_mode():
        return
    op.add_column(
        "sys_menu",
        sa.Column("access_permission", sa.String(length=100), nullable=True, comment="页面访问权限码"),
    )
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)

    for route_name, prefix in AI_PAGES:
        row = bind.execute(
            sa.text("SELECT id, permission FROM sys_menu WHERE route_name = :route_name LIMIT 1"),
            {"route_name": route_name},
        ).mappings().first()
        if not row:
            continue
        menu_id = int(row["id"])
        view_id = _insert_button(
            bind, menu, menu_id, uuid=f"{prefix.replace(':', '-')}-page-view", name="查看页面", permission=f"{prefix}:view", order=900
        )
        search_id = _insert_button(
            bind, menu, menu_id, uuid=f"{prefix.replace(':', '-')}-page-search", name="查询筛选", permission=f"{prefix}:search", order=901
        )
        query_id = bind.execute(
            sa.text("SELECT id FROM sys_menu WHERE parent_id = :menu_id AND permission = :permission AND type = 3 LIMIT 1"),
            {"menu_id": menu_id, "permission": f"{prefix}:query"},
        ).scalar()
        if not query_id:
            query_id = _insert_button(
                bind, menu, menu_id, uuid=f"{prefix.replace(':', '-')}-page-query", name="查询", permission=f"{prefix}:query", order=902
            )
        # 原有角色：保留原菜单权限语义，补齐页面查看、查询和查询筛选
        for button_id in (view_id, query_id, search_id):
            _ensure_role_button(bind, menu_id, int(button_id))
        bind.execute(
            sa.text(
                "UPDATE sys_menu SET access_permission = :access_permission, permission = NULL "
                "WHERE id = :menu_id"
            ),
            {"access_permission": f"{prefix}:view", "menu_id": menu_id},
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for route_name, prefix in AI_PAGES:
        row = bind.execute(
            sa.text("SELECT id FROM sys_menu WHERE route_name = :route_name LIMIT 1"),
            {"route_name": route_name},
        ).scalar()
        if row:
            bind.execute(
                sa.text(
                    "UPDATE sys_menu SET permission = :permission, access_permission = NULL "
                    "WHERE id = :menu_id"
                ),
                {"permission": f"{prefix}:query", "menu_id": int(row)},
            )
        for suffix in ("view", "search", "query"):
            uuid = f"{prefix.replace(':', '-')}-page-{suffix}"
            button = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
            if button:
                bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id = :id"), {"id": int(button)})
                bind.execute(sa.text("DELETE FROM sys_menu WHERE id = :id"), {"id": int(button)})
    op.drop_column("sys_menu", "access_permission")
