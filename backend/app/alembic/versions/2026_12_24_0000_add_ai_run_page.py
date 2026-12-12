"""AI 运行记录页面与权限

Revision ID: d1e2f3a4b5c7
Revises: c9d0e1f2a4b5
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "d1e2f3a4b5c7"
down_revision: str | None = "c9d0e1f2a4b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREFIX = "module_task:ai:run"


def _button(bind, menu, parent_id, *, uuid, name, permission, order):
    exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar()
    if exists:
        return int(exists)
    bind.execute(
        menu.insert().values(
            uuid=uuid,
            name=name,
            type=3,
            order=order,
            permission=permission,
            parent_id=parent_id,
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
    return int(bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid = :uuid"), {"uuid": uuid}).scalar())


def _grant(bind, role_id: int, menu_id: int) -> None:
    bind.execute(
        sa.text(
            "INSERT INTO sys_role_menus (role_id, menu_id) "
            "SELECT :role_id, :menu_id WHERE NOT EXISTS "
            "(SELECT 1 FROM sys_role_menus WHERE role_id = :role_id AND menu_id = :menu_id)"
        ),
        {"role_id": role_id, "menu_id": menu_id},
    )


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu = sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)
    task_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = 'Task' LIMIT 1")).scalar()
    if not task_id:
        return
    existing = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = 'AiRunLog' LIMIT 1")).scalar()
    if existing:
        menu_id = int(existing)
    else:
        bind.execute(
            menu.insert().values(
                uuid="ai-run-log-menu",
                name="AI 运行记录",
                type=2,
                order=39,
                permission=None,
                access_permission=f"{PREFIX}:view",
                icon="ri:route-line",
                route_name="AiRunLog",
                route_path="ai/run",
                component_path="module_task/ai/run/index",
                title="AI 运行记录",
                parent_id=int(task_id),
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
                description="查看 AI 运行轨迹",
            )
        )
        menu_id = int(bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = 'AiRunLog' LIMIT 1")).scalar())
    view_id = _button(bind, menu, menu_id, uuid="ai-run-page-view", name="查看页面", permission=f"{PREFIX}:view", order=900)
    query_id = _button(bind, menu, menu_id, uuid="ai-run-page-query", name="查询", permission=f"{PREFIX}:query", order=901)
    search_id = _button(bind, menu, menu_id, uuid="ai-run-page-search", name="查询筛选", permission=f"{PREFIX}:search", order=902)
    # 将新页面加入已有 AI 对话角色，避免上线后无人可见
    chat_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = 'Chat' LIMIT 1")).scalar()
    role_ids = []
    if chat_id:
        role_ids = [int(row[0]) for row in bind.execute(sa.text("SELECT role_id FROM sys_role_menus WHERE menu_id = :menu_id"), {"menu_id": int(chat_id)}).all()]
    for role_id in role_ids:
        for item_id in (int(menu_id), view_id, int(query_id), search_id):
            _grant(bind, role_id, item_id)


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name = 'AiRunLog' LIMIT 1")).scalar()
    if row:
        bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id = :id"), {"id": int(row)})
        bind.execute(sa.text("DELETE FROM sys_menu WHERE parent_id = :id OR id = :id"), {"id": int(row)})
