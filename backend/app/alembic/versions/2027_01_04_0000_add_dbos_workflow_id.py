"""add dbos workflow id to orchestration run

Revision ID: b9c0d1e2f3a4
Revises: a8b9c0d1e2f3
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b9c0d1e2f3a4"
down_revision: str | None = "a8b9c0d1e2f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("task_orchestration_run", schema=None) as batch_op:
        batch_op.add_column(sa.Column("dbos_workflow_id", sa.String(length=64), nullable=True, comment="DBOS workflow ID"))
        batch_op.create_index(batch_op.f("ix_task_orchestration_run_dbos_workflow_id"), ["dbos_workflow_id"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("task_orchestration_run", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_task_orchestration_run_dbos_workflow_id"))
        batch_op.drop_column("dbos_workflow_id")
