"""remove orphan dashboard permission button

Revision ID: d0e1f2a3b4c5
Revises: b8c9d0e1f2a3
Create Date: 2026-12-03 02:00:00

工作台统计接口复用 module_monitor:online:query，不再需要孤立的
module_monitor:dashboard:query 隐藏按钮。删除按钮及角色关联，避免菜单树残留。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d0e1f2a3b4c5"
down_revision: str | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PERMISSION = "module_monitor:dashboard:query"


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    menu_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.permission == PERMISSION).limit(1)
    ).scalar()
    if menu_id is None:
        return
    bind.execute(role_menu.delete().where(role_menu.c.menu_id == menu_id))
    bind.execute(menu.delete().where(menu.c.id == menu_id))


def downgrade() -> None:
    # 权限清理不可逆；如需恢复应通过新的数据修复迁移处理
    pass
