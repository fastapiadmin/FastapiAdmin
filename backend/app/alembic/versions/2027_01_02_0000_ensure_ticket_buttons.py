"""补齐生产缺失的工单权限按钮

Revision ID: d3e4f5a6b7c8
Revises: b0c1d2e3f4a5
"""
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "d3e4f5a6b7c8"
down_revision: str | None = "b0c1d2e3f4a5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BUTTONS = [
    ("ticket-view", "查看工单管理页面", "module_system:ticket:view", 900),
    ("ticket-query", "查询工单管理", "module_system:ticket:query", 901),
    ("ticket-search", "筛选工单管理", "module_system:ticket:search", 902),
    ("ticket-create", "提交工单", "module_system:ticket:create", 903),
    ("ticket-update", "处理工单", "module_system:ticket:update", 904),
    ("ticket-delete", "删除工单", "module_system:ticket:delete", 905),
    ("ticket-export", "导出工单", "module_system:ticket:export", 906),
    ("ticket-comment", "工单评论", "module_system:ticket:comment", 907),
]


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu = sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)
    parent = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_path='/system/ticket' LIMIT 1")).scalar()
    if not parent:
        return
    parent_id = int(parent)
    button_ids = []
    for uuid, name, permission, order in BUTTONS:
        row = bind.execute(
            sa.text("SELECT id FROM sys_menu WHERE parent_id=:p AND permission=:perm LIMIT 1"),
            {"p": parent_id, "perm": permission},
        ).scalar()
        if row:
            button_ids.append(int(row))
            continue
        bind.execute(menu.insert().values(
            uuid=f"ticket-page-{uuid}", name=name, type=3, order=order, permission=permission,
            parent_id=parent_id, is_deleted=False, created_time=datetime.now(UTC),
            updated_time=datetime.now(UTC), status=0, scope="web", hidden=False,
            keep_alive=True, always_show=False, affix=False, is_iframe=False,
            is_hide_tab=False, show_badge=False,
        ))
        row = bind.execute(
            sa.text("SELECT id FROM sys_menu WHERE parent_id=:p AND permission=:perm LIMIT 1"),
            {"p": parent_id, "perm": permission},
        ).scalar()
        button_ids.append(int(row))
    roles = [int(r[0]) for r in bind.execute(
        sa.text("SELECT role_id FROM sys_role_menus WHERE menu_id=:p"), {"p": parent_id}
    ).all()]
    for role_id in roles:
        for button_id in button_ids:
            bind.execute(
                sa.text(
                    "INSERT INTO sys_role_menus (role_id,menu_id) SELECT :r,:m WHERE NOT EXISTS "
                    "(SELECT 1 FROM sys_role_menus WHERE role_id=:r AND menu_id=:m)"
                ),
                {"r": role_id, "m": button_id},
            )


def downgrade() -> None:
    pass
