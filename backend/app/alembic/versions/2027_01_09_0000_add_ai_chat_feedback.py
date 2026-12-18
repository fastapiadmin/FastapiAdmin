"""add AI chat answer feedback for eval feedback loop

Revision ID: a1c2e3f4b5d6
Revises: f0e1d2c3b4a5
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a1c2e3f4b5d6"
down_revision: str | None = "f0e1d2c3b4a5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_chat_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.String(64), nullable=False),
        sa.Column("message_id", sa.String(64), nullable=False),
        sa.Column("question", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text(), nullable=False),
        sa.Column("rating", sa.String(8), nullable=False),
        sa.Column("comment", sa.String(1000), nullable=False, server_default=""),
        sa.Column("eval_record_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
    )
    op.create_index("ix_ai_chat_feedback_user_id", "ai_chat_feedback", ["user_id"])
    op.create_index("ix_ai_chat_feedback_session_id", "ai_chat_feedback", ["session_id"])
    op.create_index("ix_ai_chat_feedback_message_id", "ai_chat_feedback", ["message_id"])
    op.create_index("ix_ai_chat_feedback_status_deleted", "ai_chat_feedback", ["status", "is_deleted"])
    op.create_index("ix_ai_chat_feedback_created_deleted", "ai_chat_feedback", ["created_time", "is_deleted"])


def downgrade() -> None:
    op.drop_table("ai_chat_feedback")
