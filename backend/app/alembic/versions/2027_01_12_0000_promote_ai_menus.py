"""AI 菜单提升为一级导航并更新组件路径

Revision ID: 8f2e4c6a9b1d
Revises: 247d7bc30d92
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "8f2e4c6a9b1d"
down_revision: str | None = "247d7bc30d92"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_AI_ROUTES = (
    "ai/chat",
    "ai/memory",
    "ai/agent",
    "ai/team",
    "ai/skill",
    "ai/mcp",
    "ai/run",
    "ai/workflow",
)
_TASK_ROUTES = ("/task", "task")
_COMPONENT_PATH_FROM = "module_task/ai/"
_COMPONENT_PATH_TO = "module_ai/"


def _menu_table(bind: sa.Connection) -> sa.Table:
    return sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu = _menu_table(bind)
    bind.execute(
        menu.update()
        .where(menu.c.scope == "web", menu.c.route_path.in_(_AI_ROUTES))
        .values(
            parent_id=None,
            component_path=sa.func.replace(
                menu.c.component_path, _COMPONENT_PATH_FROM, _COMPONENT_PATH_TO
            ),
            updated_time=sa.func.now(),
        )
    )
    bind.execute(
        menu.update()
        .where(menu.c.scope == "web", menu.c.route_path == "ai/chat")
        .values(order=5, updated_time=sa.func.now())
    )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu = _menu_table(bind)
    task_id = bind.execute(
        sa.select(menu.c.id)
        .where(menu.c.scope == "web", menu.c.route_path.in_(_TASK_ROUTES))
        .limit(1)
    ).scalar_one_or_none()
    values: dict[str, sa.ColumnElement | None] = {
        "component_path": sa.func.replace(
            menu.c.component_path, _COMPONENT_PATH_TO, _COMPONENT_PATH_FROM
        ),
        "updated_time": sa.func.now(),
    }
    if task_id is not None:
        values["parent_id"] = task_id
    bind.execute(
        menu.update()
        .where(menu.c.scope == "web", menu.c.route_path.in_(_AI_ROUTES))
        .values(**values)
    )
    bind.execute(
        menu.update()
        .where(menu.c.scope == "web", menu.c.route_path == "ai/chat")
        .values(order=4, updated_time=sa.func.now())
    )
