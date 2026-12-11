"""菜单/字典/公告/日志页面访问权限

Revision ID: e2f3a4b5c6d7
Revises: c9d0e1f2a3b4
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "e2f3a4b5c6d7"
down_revision: str | None = "c9d0e1f2a3b4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PAGES = (
    ("Menu", "module_system:menu"),
    ("Dict", "module_system:dict_type"),
    ("Notice", "module_system:notice"),
    ("Log", "module_system:log"),
)


def _button(bind, menu, parent_id, *, uuid, name, permission, order):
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


def _grant(bind, menu_id: int, button_id: int) -> None:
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
    bind = op.get_bind()
    menu = sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)
    for route_name, prefix in PAGES:
        row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = :route_name LIMIT 1"), {"route_name": route_name}).scalar()
        if not row:
            continue
        menu_id = int(row)
        slug = prefix.rsplit(":", 1)[-1]
        view_id = _button(bind, menu, menu_id, uuid=f"content-{slug}-page-view", name="查看页面", permission=f"{prefix}:view", order=900)
        search_id = _button(bind, menu, menu_id, uuid=f"content-{slug}-page-search", name="查询筛选", permission=f"{prefix}:search", order=901)
        query_id = bind.execute(
            sa.text("SELECT id FROM sys_menu WHERE parent_id = :menu_id AND permission = :permission AND type = 3 LIMIT 1"),
            {"menu_id": menu_id, "permission": f"{prefix}:query"},
        ).scalar()
        if not query_id:
            query_id = _button(bind, menu, menu_id, uuid=f"content-{slug}-page-query", name="查询", permission=f"{prefix}:query", order=902)
        for button_id in (view_id, int(query_id), search_id):
            _grant(bind, menu_id, button_id)
        bind.execute(
            sa.text("UPDATE sys_menu SET access_permission = :access, permission = NULL WHERE id = :menu_id"),
            {"access": f"{prefix}:view", "menu_id": menu_id},
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for route_name, prefix in PAGES:
        row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = :route_name LIMIT 1"), {"route_name": route_name}).scalar()
        if row:
            bind.execute(
                sa.text("UPDATE sys_menu SET permission = :permission, access_permission = NULL WHERE id = :menu_id"),
                {"permission": f"{prefix}:query", "menu_id": int(row)},
            )
        slug = prefix.rsplit(":", 1)[-1]
        for suffix in ("view", "search"):
            uuid = f"content-{slug}-page-{suffix}"
            button = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
            if button:
                bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id = :id"), {"id": int(button)})
                bind.execute(sa.text("DELETE FROM sys_menu WHERE id = :id"), {"id": int(button)})
