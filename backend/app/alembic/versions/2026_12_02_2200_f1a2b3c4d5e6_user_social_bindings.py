"""add user social bindings

Revision ID: f1a2b3c4d5e6
Revises: e0f1a2b3c4d5
Create Date: 2026-12-02 22:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f1a2b3c4d5e6"
down_revision: str | None = "e0f1a2b3c4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "sys_user_social",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("uuid", sa.String(length=64), nullable=False, unique=True),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("sys_user.id", ondelete="CASCADE", onupdate="CASCADE"), nullable=False),
        sa.Column("platform", sa.String(length=20), nullable=False),
        sa.Column("open_id", sa.String(length=128), nullable=False),
        sa.Column("union_id", sa.String(length=128), nullable=True),
        sa.Column("session_key", sa.String(length=255), nullable=True),
        sa.Column("nickname", sa.String(length=64), nullable=True),
        sa.Column("avatar", sa.String(length=255), nullable=True),
        sa.UniqueConstraint("platform", "open_id", name="uq_user_social_platform_open_id"),
        comment="第三方社交账号绑定表",
    )
    op.create_index("ix_sys_user_social_user_id", "sys_user_social", ["user_id"])
    op.create_index("ix_sys_user_social_is_deleted", "sys_user_social", ["is_deleted"])


def downgrade() -> None:
    op.drop_index("ix_sys_user_social_is_deleted", table_name="sys_user_social")
    op.drop_index("ix_sys_user_social_user_id", table_name="sys_user_social")
    op.drop_table("sys_user_social")
