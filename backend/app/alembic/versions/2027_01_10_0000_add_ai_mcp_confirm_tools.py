"""MCP 工具人工确认名单

Revision ID: a2b3c4d5e6f7
Revises: a1c2e3f4b5d6
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a2b3c4d5e6f7"
down_revision: str | None = "a1c2e3f4b5d6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ai_mcp_server",
        sa.Column("confirm_tools", sa.JSON(), nullable=True, comment="需人工确认的工具名"),
    )


def downgrade() -> None:
    op.drop_column("ai_mcp_server", "confirm_tools")
