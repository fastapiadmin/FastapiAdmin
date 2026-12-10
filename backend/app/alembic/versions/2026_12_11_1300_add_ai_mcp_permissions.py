"""AI MCP 按钮权限

Revision ID: f9a0b1c2d3e4
Revises: e7f8a9b0c1d2
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "f9a0b1c2d3e4"
down_revision: str | None = "e7f8a9b0c1d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    parent = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE route_name = 'AiAgentCenter' LIMIT 1")
    ).scalar()
    if parent is None:
        return
    buttons = [
        ("ai-mcp-query", "查询 MCP", "module_task:ai:mcp:query"),
        ("ai-mcp-create", "新增 MCP", "module_task:ai:mcp:create"),
        ("ai-mcp-update", "编辑 MCP", "module_task:ai:mcp:update"),
        ("ai-mcp-delete", "删除 MCP", "module_task:ai:mcp:delete"),
    ]
    for uuid, name, permission in buttons:
        exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
        if exists:
            continue
        bind.execute(
            menu.insert().values(
                uuid=uuid,
                name=name,
                type=3,
                order=999,
                permission=permission,
                parent_id=parent,
                is_deleted=False,
                created_time=datetime.now(UTC),
                updated_time=datetime.now(UTC),
                status=0,
                scope="web",
                hidden=False,
                keep_alive=True,
                always_show=False,
                affix=False,
                is_iframe=False,
                is_hide_tab=False,
                show_badge=False,
            )
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM sys_menu WHERE uuid LIKE 'ai-mcp-%'"))
