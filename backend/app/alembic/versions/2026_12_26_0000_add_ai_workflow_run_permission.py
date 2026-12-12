"""AI Workflow 试运行权限

Revision ID: f2a3b4c5d6e9
Revises: e1f2a3b4c5d8
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "f2a3b4c5d6e9"
down_revision: str | None = "e1f2a3b4c5d8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu = sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)
    menu_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='AiWorkflowCenter' LIMIT 1")).scalar()
    if not menu_id:
        return
    exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid='ai-workflow-page-run'")).scalar()
    if not exists:
        bind.execute(menu.insert().values(
            uuid="ai-workflow-page-run", name="试运行", type=3, order=906,
            permission="module_task:ai:workflow:run", parent_id=int(menu_id),
            is_deleted=False, created_time=datetime.now(UTC), updated_time=datetime.now(UTC),
            status=0, scope="web", hidden=False, keep_alive=True, always_show=False,
            affix=False, is_iframe=False, is_hide_tab=False, show_badge=False,
        ))
        exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid='ai-workflow-page-run'")).scalar()
    roles = [int(row[0]) for row in bind.execute(sa.text("SELECT role_id FROM sys_role_menus WHERE menu_id=:m"), {"m": int(menu_id)}).all()]
    for role_id in roles:
        bind.execute(sa.text(
            "INSERT INTO sys_role_menus (role_id, menu_id) SELECT :r, :m WHERE NOT EXISTS "
            "(SELECT 1 FROM sys_role_menus WHERE role_id=:r AND menu_id=:m)"
        ), {"r": role_id, "m": int(exists)})


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid='ai-workflow-page-run'")).scalar()
    if row:
        bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id=:m"), {"m": int(row)})
        bind.execute(sa.text("DELETE FROM sys_menu WHERE id=:m"), {"m": int(row)})
