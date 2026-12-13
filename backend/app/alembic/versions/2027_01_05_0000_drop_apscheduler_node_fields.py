"""drop APScheduler-only node fields

Revision ID: c0d1e2f3a4b5
Revises: b9c0d1e2f3a4
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c0d1e2f3a4b5"
down_revision: str | None = "b9c0d1e2f3a4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("jobstore", "executor", "coalesce", "max_instances", "start_date", "end_date")


def upgrade() -> None:
    with op.batch_alter_table("task_cornjob_node", schema=None) as batch_op:
        for column in _COLUMNS:
            batch_op.drop_column(column)


def downgrade() -> None:
    with op.batch_alter_table("task_cornjob_node", schema=None) as batch_op:
        batch_op.add_column(sa.Column("jobstore", sa.String(length=64), nullable=True, comment="存储器"))
        batch_op.add_column(sa.Column("executor", sa.String(length=64), nullable=True, comment="执行器"))
        batch_op.add_column(sa.Column("coalesce", sa.Boolean(), nullable=True, comment="是否合并运行"))
        batch_op.add_column(sa.Column("max_instances", sa.Integer(), nullable=True, comment="最大实例数"))
        batch_op.add_column(sa.Column("start_date", sa.String(length=64), nullable=True, comment="开始时间"))
        batch_op.add_column(sa.Column("end_date", sa.String(length=64), nullable=True, comment="结束时间"))
