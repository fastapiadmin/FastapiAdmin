"""extend sys_version.content for full changelog

Revision ID: e1f2a3b4c5d6
Revises: d7e8f9a0b1c2
Create Date: 2026-12-06 01:00:00
"""

from __future__ import annotations

from alembic import op
from sqlalchemy import Text
from sqlalchemy.dialects.mysql import LONGTEXT

revision: str = "e1f2a3b4c5d6"
down_revision: str | None = "d7e8f9a0b1c2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "mysql":
        op.alter_column(
            "sys_version",
            "content",
            existing_type=Text(),
            type_=LONGTEXT(),
            existing_nullable=True,
        )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "mysql":
        op.alter_column(
            "sys_version",
            "content",
            existing_type=LONGTEXT(),
            type_=Text(),
            existing_nullable=True,
        )
