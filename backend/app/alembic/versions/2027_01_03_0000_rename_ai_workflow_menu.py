"""AI Workflow 菜单改名为 AI工作流

Revision ID: a8b9c0d1e2f3
Revises: f7a8b9c0d1e2
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "a8b9c0d1e2f3"
down_revision: str | None = "f7a8b9c0d1e2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for column in ("name", "title", "description"):
        bind.execute(
            sa.text(
                f"UPDATE sys_menu SET {column}=REPLACE({column}, 'AI Workflow', 'AI工作流') "
                f"WHERE {column} LIKE '%AI Workflow%'"
            )
        )


def downgrade() -> None:
    pass
