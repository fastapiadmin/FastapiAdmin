"""回填生产工单按钮权限标识

Revision ID: e6f7a8b9c0d1
Revises: d3e4f5a6b7c8
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "e6f7a8b9c0d1"
down_revision: str | None = "d3e4f5a6b7c8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

BUTTONS = {
    "ticket-page-ticket-view": "module_system:ticket:view",
    "ticket-page-ticket-query": "module_system:ticket:query",
    "ticket-page-ticket-search": "module_system:ticket:search",
    "ticket-page-ticket-create": "module_system:ticket:create",
    "ticket-page-ticket-update": "module_system:ticket:update",
    "ticket-page-ticket-delete": "module_system:ticket:delete",
    "ticket-page-ticket-export": "module_system:ticket:export",
    "ticket-page-ticket-comment": "module_system:ticket:comment",
}


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for uuid, permission in BUTTONS.items():
        bind.execute(
            sa.text("UPDATE sys_menu SET permission=:perm WHERE uuid=:uuid"),
            {"perm": permission, "uuid": uuid},
        )


def downgrade() -> None:
    pass
