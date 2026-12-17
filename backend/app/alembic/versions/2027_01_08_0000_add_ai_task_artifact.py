"""add AI task result and attachment persistence

Revision ID: f0e1d2c3b4a5
Revises: c2d3e4f5a6b7
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f0e1d2c3b4a5"
down_revision: str | None = "c2d3e4f5a6b7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_task_artifact",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_id", sa.Integer(), nullable=True),
        sa.Column("updated_id", sa.Integer(), nullable=True),
        sa.Column("deleted_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False, server_default="active"),
        sa.Column("task_type", sa.String(16), nullable=False),
        sa.Column("task_id", sa.String(100), nullable=False),
        sa.Column("task_title", sa.String(200), nullable=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False, server_default="result"),
        sa.Column("format", sa.String(32), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("file_path", sa.String(500), nullable=True),
        sa.Column("file_url", sa.String(1000), nullable=True),
        sa.Column("file_name", sa.String(255), nullable=True),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
    )
    op.create_index("ix_ai_task_artifact_task_type", "ai_task_artifact", ["task_type"])
    op.create_index("ix_ai_task_artifact_task_id", "ai_task_artifact", ["task_id"])
    op.create_index("ix_ai_task_artifact_kind", "ai_task_artifact", ["kind"])
    op.create_index("ix_ai_task_artifact_created_id", "ai_task_artifact", ["created_id"])
    op.create_index("ix_ai_task_artifact_status_deleted", "ai_task_artifact", ["status", "is_deleted"])
    op.create_index("ix_ai_task_artifact_created_deleted", "ai_task_artifact", ["created_time", "is_deleted"])


def downgrade() -> None:
    op.drop_table("ai_task_artifact")
