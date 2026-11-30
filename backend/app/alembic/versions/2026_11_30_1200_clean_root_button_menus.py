"""clean root-level button menu rows

Revision ID: c8d9e0f1a2b3
Revises: b7c8d9e0f1a2
Create Date: 2026-11-30 12:00:00

按钮权限必须挂在页面菜单下。历史数据中 7 条 module_monitor 按钮的 parent_id
被置空，菜单管理因此把它们当成一级菜单展示（分析页-、工作台- 等旧名称）。
这里统一清理所有 parent_id 为空的 type=3 按钮，并同步删除角色关联。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c8d9e0f1a2b3"
down_revision: str | None = "b7c8d9e0f1a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    root_button_ids = [
        row.id
        for row in bind.execute(
            sa.select(menu.c.id).where(menu.c.type == 3, menu.c.parent_id.is_(None))
        ).all()
    ]
    if not root_button_ids:
        return

    bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(root_button_ids)))
    bind.execute(menu.delete().where(menu.c.id.in_(root_button_ids)))


def downgrade() -> None:
    # 清理错误层级的数据不可逆；按钮应由页面菜单重新授权
    pass
