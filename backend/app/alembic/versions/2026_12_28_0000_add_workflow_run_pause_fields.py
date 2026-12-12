"""AI Workflow 运行暂停字段

Revision ID: c5d6e7f8a9b0
Revises: b3c4d5e6f7a9
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c5d6e7f8a9b0"
down_revision: str | None = "b3c4d5e6f7a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("ai_workflow_run", sa.Column("workflow_id", sa.Integer(), nullable=True))
    op.add_column("ai_workflow_run", sa.Column("agno_run_id", sa.String(100), nullable=True))
    op.add_column("ai_workflow_run", sa.Column("requirements", sa.JSON(), nullable=True))
    op.create_index("ix_ai_workflow_run_workflow_id", "ai_workflow_run", ["workflow_id"])
    op.create_index("ix_ai_workflow_run_agno_run_id", "ai_workflow_run", ["agno_run_id"])


def downgrade() -> None:
    op.drop_index("ix_ai_workflow_run_agno_run_id", table_name="ai_workflow_run")
    op.drop_index("ix_ai_workflow_run_workflow_id", table_name="ai_workflow_run")
    op.drop_column("ai_workflow_run", "requirements")
    op.drop_column("ai_workflow_run", "agno_run_id")
    op.drop_column("ai_workflow_run", "workflow_id")
