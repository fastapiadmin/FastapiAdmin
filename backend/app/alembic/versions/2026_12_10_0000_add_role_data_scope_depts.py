"""自定义数据权限：角色绑定部门

Revision ID: f2a3b4c5d6e7
Revises: e1f2a3b4c5d6
"""

import sqlalchemy as sa
from alembic import op

revision: str = "f2a3b4c5d6e7"
down_revision: str | None = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("sys_role", sa.Column("data_scope_depts", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("sys_role", "data_scope_depts")
