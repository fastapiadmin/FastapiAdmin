"""修复工单按钮权限码

Revision ID: b8c9d0e1f2a4
Revises: a7b8c9d0e1f3
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "b8c9d0e1f2a4"
down_revision: str | None = "a7b8c9d0e1f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ACTIONS = (
    ("view", "module_system:ticket:view"),
    ("query", "module_system:ticket:query"),
    ("search", "module_system:ticket:search"),
    ("create", "module_system:ticket:create"),
    ("update", "module_system:ticket:update"),
    ("delete", "module_system:ticket:delete"),
    ("export", "module_system:ticket:export"),
    ("comment", "module_system:ticket:comment"),
)


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for action, permission in ACTIONS:
        bind.execute(
            sa.text("UPDATE sys_menu SET permission = :permission WHERE uuid = :uuid"),
            {"permission": permission, "uuid": f"ticket-page-{action}"},
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for action, _ in ACTIONS:
        bind.execute(
            sa.text("UPDATE sys_menu SET permission = NULL WHERE uuid = :uuid"),
            {"uuid": f"ticket-page-{action}"},
        )
