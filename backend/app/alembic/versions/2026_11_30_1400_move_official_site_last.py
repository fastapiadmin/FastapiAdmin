"""move official site menu to the end

Revision ID: e0f1a2b3c4d5
Revises: d9e0f1a2b3c4
Create Date: 2026-11-30 14:00:00
"""

from collections.abc import Sequence

from alembic import op

revision: str = "e0f1a2b3c4d5"
down_revision: str | None = "d9e0f1a2b3c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    order_column = op.get_bind().dialect.identifier_preparer.quote("order")
    op.execute(f"UPDATE sys_menu SET {order_column}=99 WHERE name='项目官网' AND scope='web' AND is_deleted=false")


def downgrade() -> None:
    order_column = op.get_bind().dialect.identifier_preparer.quote("order")
    op.execute(f"UPDATE sys_menu SET {order_column}=3 WHERE name='项目官网' AND scope='web' AND is_deleted=false")
