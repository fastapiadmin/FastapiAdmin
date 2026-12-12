"""AI Workflow 运行记录

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e9
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b3c4d5e6f7a9"
down_revision: str | None = "f2a3b4c5d6e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_workflow_run",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_id", sa.Integer(), nullable=True),
        sa.Column("updated_id", sa.Integer(), nullable=True),
        sa.Column("deleted_id", sa.Integer(), nullable=True),
        sa.Column("workflow_code", sa.String(64), nullable=False),
        sa.Column("workflow_name", sa.String(64), nullable=False),
        sa.Column("session_id", sa.String(100), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="running"),
        sa.Column("input_message", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("steps", sa.JSON(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
    )
    op.create_index("ix_ai_workflow_run_workflow_code", "ai_workflow_run", ["workflow_code"])
    op.create_index("ix_ai_workflow_run_session_id", "ai_workflow_run", ["session_id"])
    op.create_index("ix_ai_workflow_run_status_deleted", "ai_workflow_run", ["status", "is_deleted"])
    op.create_index("ix_ai_workflow_run_created_deleted", "ai_workflow_run", ["created_time", "is_deleted"])


def downgrade() -> None:
    op.drop_table("ai_workflow_run")
