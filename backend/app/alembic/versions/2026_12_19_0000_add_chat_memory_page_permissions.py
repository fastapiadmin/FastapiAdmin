"""AI 对话/会话记录页面访问权限

Revision ID: e5f6a7b8c9d0
Revises: d4e5f6a7b8c9
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "e5f6a7b8c9d0"
down_revision: str | None = "d4e5f6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# route_name, access prefix, query permission prefix
PAGES = (
    ("Chat", "module_task:ai:chat", "module_task:ai:chat"),
    ("Memory", "module_task:ai:chat:memory", "module_task:ai:chat"),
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
    for route_name, access_prefix, query_prefix in PAGES:
        row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = :route_name LIMIT 1"), {"route_name": route_name}).scalar()
        if not row:
            continue
        menu_id = int(row)
        slug = route_name.lower()
        view_id = _button(bind, menu, menu_id, uuid=f"ai-{slug}-page-view", name="查看页面", permission=f"{access_prefix}:view", order=900)
        search_id = _button(bind, menu, menu_id, uuid=f"ai-{slug}-page-search", name="查询筛选", permission=f"{access_prefix}:search", order=901)
        query_id = bind.execute(
            sa.text("SELECT id FROM sys_menu WHERE parent_id = :menu_id AND permission = :permission AND type = 3 LIMIT 1"),
            {"menu_id": menu_id, "permission": f"{query_prefix}:query"},
        ).scalar()
        if not query_id:
            query_id = _button(bind, menu, menu_id, uuid=f"ai-{slug}-page-query", name="查询", permission=f"{query_prefix}:query", order=902)
        for button_id in (view_id, int(query_id), search_id):
            _grant(bind, menu_id, button_id)
        bind.execute(
            sa.text("UPDATE sys_menu SET access_permission = :access, permission = NULL WHERE id = :menu_id"),
            {"access": f"{access_prefix}:view", "menu_id": menu_id},
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for route_name, _access_prefix, _ in PAGES:
        row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = :route_name LIMIT 1"), {"route_name": route_name}).scalar()
        if row:
            bind.execute(
                sa.text("UPDATE sys_menu SET permission = 'module_task:ai:chat:query', access_permission = NULL WHERE id = :menu_id"),
                {"menu_id": int(row)},
            )
        slug = route_name.lower()
        for suffix in ("view", "search", "query"):
            uuid = f"ai-{slug}-page-{suffix}"
            button = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
            if button:
                bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id = :id"), {"id": int(button)})
                bind.execute(sa.text("DELETE FROM sys_menu WHERE id = :id"), {"id": int(button)})
