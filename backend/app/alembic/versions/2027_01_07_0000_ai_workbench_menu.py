"""simplify AI navigation into one workbench entry

Revision ID: c2d3e4f5a6b7
Revises: e9f1a2b3c4d5
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "c2d3e4f5a6b7"
down_revision: str | None = "e9f1a2b3c4d5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_HIDDEN_ROUTES = (
    "ai/memory",
    "ai/agent",
    "ai/team",
    "ai/skill",
    "ai/mcp",
    "ai/run",
    "ai/workflow",
)


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)

    bind.execute(
        menu.update()
        .where(menu.c.route_path.in_(_HIDDEN_ROUTES))
        .values(hidden=True, always_show=False, updated_time=sa.func.now())
    )
    bind.execute(
        menu.update()
        .where(menu.c.route_path == "ai/chat")
        .values(
            name="AI 工作台",
            title="AI 工作台",
            description="项目内部 AI 工作台：对话、项目工具、任务与自动化入口",
            updated_time=sa.func.now(),
        )
    )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    bind.execute(
        menu.update()
        .where(menu.c.route_path.in_(_HIDDEN_ROUTES))
        .values(hidden=False, updated_time=sa.func.now())
    )
    bind.execute(
        menu.update()
        .where(menu.c.route_path == "ai/chat")
        .values(
            name="AI智能助手",
            title="AI智能助手",
            description=None,
            updated_time=sa.func.now(),
        )
    )
