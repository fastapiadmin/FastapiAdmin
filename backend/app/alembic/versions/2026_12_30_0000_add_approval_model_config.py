"""审批索引保存模型配置

Revision ID: f8a9b0c1d2e3
Revises: d6e7f8a9b0c1
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f8a9b0c1d2e3"
down_revision: str | None = "d6e7f8a9b0c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ai_tool_approval", sa.Column("model_config", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("ai_tool_approval", "model_config")
