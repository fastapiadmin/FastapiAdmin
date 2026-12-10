"""知识库评测记录

Revision ID: a3b4c5d6e7f8
Revises: f2a3b4c5d6e7
"""

import sqlalchemy as sa
from alembic import op

revision: str = "a3b4c5d6e7f8"
down_revision: str | None = "f2a3b4c5d6e7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_eval_record",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(length=64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("eval_type", sa.String(length=20), nullable=False),
        sa.Column("cases", sa.JSON(), nullable=True),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
    )
    op.create_index("ix_ai_eval_record_eval_type", "ai_eval_record", ["eval_type"])
    op.create_index("ix_ai_eval_record_user_id", "ai_eval_record", ["user_id"])
    op.create_index("ix_ai_eval_record_created_deleted", "ai_eval_record", ["created_time", "is_deleted"])
    op.create_index("ix_ai_eval_record_status_deleted", "ai_eval_record", ["status", "is_deleted"])


def downgrade() -> None:
    op.drop_table("ai_eval_record")
