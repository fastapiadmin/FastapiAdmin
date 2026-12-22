"""隐藏 AI 智能助手菜单，保留快速入口路由

Revision ID: c9f0e1a2b3c4
Revises: 3a5f19b67c45
Create Date: 2026-12-05

AI 智能助手改为独立页面后从侧栏移除，仅通过快速入口进入。
"""
from collections.abc import Sequence

from alembic import op

revision: str = "c9f0e1a2b3c4"
down_revision: str | None = "3a5f19b67c45"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("UPDATE sys_menu SET hidden=true WHERE route_name = 'Chat'")
    op.execute("UPDATE sys_menu SET redirect = '/ai/memory' WHERE route_name = 'AI'")


def downgrade() -> None:
    op.execute("UPDATE sys_menu SET hidden=false WHERE route_name = 'Chat'")
    op.execute("UPDATE sys_menu SET redirect = '/ai/chat' WHERE route_name = 'AI'")
