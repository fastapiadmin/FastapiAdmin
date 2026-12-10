"""MCP 工具级权限映射

Revision ID: b2c3d4e5f6a7
Revises: f9a0b1c2d3e4
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: str | None = "f9a0b1c2d3e4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ai_mcp_server", sa.Column("tool_permissions", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("ai_mcp_server", "tool_permissions")
