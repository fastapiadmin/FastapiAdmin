"""clean dead role-dept links and obsolete workflow buttons

Revision ID: b7c8d9e0f1a2
Revises: a6b7c8d9e0f1
Create Date: 2026-11-29 10:00:00

- ``sys_role_depts`` was only used by the abandoned custom data-scope path and is empty.
- Old workflow approval buttons (publish/approve/monitor/manage and a duplicate execute)
  are no longer used; the active orchestration page needs query/create/update/delete/execute.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy import inspect

revision: str = "b7c8d9e0f1a2"
down_revision: str | None = "a6b7c8d9e0f1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OBSOLETE_BUTTON_UUIDS = (
    "workflow-menu-6",          # duplicate execute
    "workflow-menu-publish",
    "workflow-menu-approve",
    "workflow-menu-monitor",
    "workflow-menu-manage",
)


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    menu_ids = [
        row.id
        for row in bind.execute(
            sa.select(menu.c.id).where(menu.c.uuid.in_(OBSOLETE_BUTTON_UUIDS))
        ).all()
    ]
    if menu_ids:
        bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(menu_ids)))
        bind.execute(menu.delete().where(menu.c.id.in_(menu_ids)))

    tables = set(inspect(bind).get_table_names())
    if "sys_role_depts" in tables:
        op.drop_table("sys_role_depts")
    if "example_demo" in tables:
        op.drop_table("example_demo")


def downgrade() -> None:
    # 历史死表/废弃按钮，不重建
    pass
