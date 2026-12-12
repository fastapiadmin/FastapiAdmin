"""角色列权限

Revision ID: c9d0e1f2a4b5
Revises: b8c9d0e1f2a4
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "c9d0e1f2a4b5"
down_revision: str | None = "b8c9d0e1f2a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if context.is_offline_mode():
        return
    op.add_column(
        "sys_role",
        sa.Column("column_permissions", sa.JSON(), nullable=True, comment="列权限：页面路径 -> 允许的列 key"),
    )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    op.drop_column("sys_role", "column_permissions")
