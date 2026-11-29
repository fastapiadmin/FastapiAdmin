"""clean orphan menu rows

Revision ID: e4f5a6b7c8d9
Revises: d1e2f3a4b5c6
Create Date: 2026-11-29 08:15:00

删除父菜单已不存在但子按钮仍残留的菜单记录。

历史背景：workflow_engine 迁移移除了 storage 父菜单，但没有删除其按钮子节点，
导致菜单树把孤儿按钮提升为根节点。这里做一次通用数据清理，并同步删除角色关联。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e4f5a6b7c8d9"
down_revision: str | None = "d1e2f3a4b5c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    rows = bind.execute(sa.select(menu.c.id, menu.c.parent_id)).all()
    existing_ids = {row.id for row in rows}
    orphan_ids = [
        row.id
        for row in rows
        if row.parent_id not in (None, 0) and row.parent_id not in existing_ids
    ]

    if not orphan_ids:
        return

    bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(orphan_ids)))
    bind.execute(menu.delete().where(menu.c.id.in_(orphan_ids)))


def downgrade() -> None:
    # 数据清理不可逆；保留空实现
    pass
