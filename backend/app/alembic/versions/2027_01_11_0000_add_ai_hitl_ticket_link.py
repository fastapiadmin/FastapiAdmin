"""AI 工具待确认关联系统工单

Revision ID: 247d7bc30d92
Revises: a2b3c4d5e6f7
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "247d7bc30d92"
down_revision: str | None = "a2b3c4d5e6f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "ai_tool_approval",
        sa.Column("ticket_id", sa.Integer(), nullable=True, comment="AI 待确认工单 ID"),
    )
    op.create_index("ix_ai_tool_approval_ticket_id", "ai_tool_approval", ["ticket_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ai_tool_approval_ticket_id", table_name="ai_tool_approval")
    op.drop_column("ai_tool_approval", "ticket_id")
