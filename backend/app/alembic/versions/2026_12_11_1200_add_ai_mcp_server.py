"""AI MCP Server

Revision ID: e7f8a9b0c1d2
Revises: c6d7e8f9a0b1
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7f8a9b0c1d2"
down_revision: str | None = "c6d7e8f9a0b1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _base_cols() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(length=64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_id", sa.Integer(), nullable=True),
        sa.Column("updated_id", sa.Integer(), nullable=True),
        sa.Column("deleted_id", sa.Integer(), nullable=True),
    ]


def upgrade() -> None:
    op.add_column("ai_agent_definition", sa.Column("mcp_server_codes", sa.JSON(), nullable=True))
    op.create_table(
        "ai_mcp_server",
        *_base_cols(),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("transport", sa.String(16), nullable=False, server_default="streamable-http"),
        sa.Column("command", sa.Text(), nullable=True),
        sa.Column("url", sa.String(500), nullable=True),
        sa.Column("allowed_tools", sa.JSON(), nullable=True),
        sa.Column("timeout_seconds", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("status", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ai_mcp_server_code", "ai_mcp_server", ["code"])
    op.create_index("ix_ai_mcp_server_status_deleted", "ai_mcp_server", ["status", "is_deleted"])
    op.create_index("ix_ai_mcp_server_created_deleted", "ai_mcp_server", ["created_time", "is_deleted"])


def downgrade() -> None:
    op.drop_table("ai_mcp_server")
    op.drop_column("ai_agent_definition", "mcp_server_codes")
