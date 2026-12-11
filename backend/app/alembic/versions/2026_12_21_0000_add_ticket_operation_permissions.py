"""工单操作权限

Revision ID: a7b8c9d0e1f3
Revises: f6a7b8c9d0e1
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "a7b8c9d0e1f3"
down_revision: str | None = "f6a7b8c9d0e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ROUTE_NAME = "ModuleTicket"
PREFIX = "module_system:ticket"
ACTIONS = (
    ("create", "提交工单", 903),
    ("update", "处理工单", 904),
    ("delete", "删除工单", 905),
    ("export", "导出工单", 906),
    ("comment", "工单评论", 907),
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
    row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = :route_name LIMIT 1"), {"route_name": ROUTE_NAME}).scalar()
    if not row:
        return
    menu_id = int(row)
    for action, name, order in ACTIONS:
        button_id = _button(
            bind, menu, menu_id,
            uuid=f"ticket-page-{action}", name=name,
            permission=f"{PREFIX}:{action}", order=order,
        )
        _grant(bind, menu_id, button_id)


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for action, _, _ in ACTIONS:
        uuid = f"ticket-page-{action}"
        button = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
        if button:
            bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id = :id"), {"id": int(button)})
            bind.execute(sa.text("DELETE FROM sys_menu WHERE id = :id"), {"id": int(button)})
