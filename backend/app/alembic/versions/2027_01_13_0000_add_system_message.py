"""add system message center

Revision ID: 9c7e6a5b4d3f
Revises: 8f2e4c6a9b1d
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "9c7e6a5b4d3f"
down_revision: str | None = "8f2e4c6a9b1d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sys_message",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(128), nullable=False),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("message_type", sa.String(32), nullable=False, server_default="system"),
        sa.Column("biz_type", sa.String(32), nullable=True),
        sa.Column("biz_id", sa.String(64), nullable=True),
        sa.Column("link", sa.String(255), nullable=True),
        sa.Column("is_read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("read_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dedupe_key", sa.String(191), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["sys_user.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
        sa.UniqueConstraint("user_id", "dedupe_key", name="uq_sys_message_user_dedupe"),
    )
    op.create_index("ix_sys_message_user_read", "sys_message", ["user_id", "is_read", "is_deleted"])
    op.create_index("ix_sys_message_user_created", "sys_message", ["user_id", "created_time"])


def downgrade() -> None:
    op.drop_table("sys_message")
