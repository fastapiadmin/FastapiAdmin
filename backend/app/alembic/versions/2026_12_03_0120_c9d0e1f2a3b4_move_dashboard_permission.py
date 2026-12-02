"""move dashboard permission under workbench page

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2026-12-03 01:20:00

工作台统计是首页接口权限，不应直接挂在“监控管理”目录下。
补一个隐藏的 web 工作台页面菜单，把按钮权限移到该页面下，并同步 USER 角色。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9d0e1f2a3b4"
down_revision: str | None = "b8c9d0e1f2a3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DASHBOARD_PERMISSION = "module_monitor:dashboard:query"
PAGE_UUID = "workbench-page"


def _get_or_create_page(bind, menu) -> int:
    page_id = bind.execute(
        sa.select(menu.c.id).where(
            menu.c.uuid == PAGE_UUID,
            menu.c.is_deleted == 0,
        ).limit(1)
    ).scalar()
    if page_id is not None:
        return int(page_id)
    result = bind.execute(
        menu.insert().values(
            name="工作台",
            title="工作台",
            type=2,
            order=0,
            permission=None,
            icon="ri:dashboard-line",
            route_name="DashboardWork",
            route_path="/home",
            component_path="dashboard/home/index",
            redirect=None,
            hidden=1,
            keep_alive=1,
            always_show=0,
            params=None,
            affix=0,
            link=None,
            is_iframe=0,
            is_hide_tab=0,
            active_path=None,
            show_badge=0,
            show_text_badge=None,
            scope="web",
            status=0,
            description="工作台首页（用于挂载工作台接口权限）",
            parent_id=None,
            uuid=PAGE_UUID,
            is_deleted=0,
            created_time=sa.func.now(),
            updated_time=sa.func.now(),
        )
    )
    return int(result.inserted_primary_key[0])


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    role = sa.Table("sys_role", metadata, autoload_with=bind)

    page_id = _get_or_create_page(bind, menu)
    dashboard_id = bind.execute(
        sa.select(menu.c.id).where(
            menu.c.permission == DASHBOARD_PERMISSION,
            menu.c.is_deleted == 0,
        ).limit(1)
    ).scalar()
    if dashboard_id is not None:
        bind.execute(
            menu.update()
            .where(menu.c.id == dashboard_id)
            .values(parent_id=page_id, hidden=1)
        )

    role_id = bind.execute(
        sa.select(role.c.id).where(role.c.code == "USER", role.c.is_deleted == 0).limit(1)
    ).scalar()
    if role_id is None:
        return
    for menu_id in (page_id, dashboard_id):
        if menu_id is None:
            continue
        exists = bind.execute(
            sa.select(role_menu.c.role_id).where(
                role_menu.c.role_id == role_id,
                role_menu.c.menu_id == menu_id,
            )
        ).scalar()
        if exists is None:
            bind.execute(role_menu.insert().values(role_id=role_id, menu_id=menu_id))


def downgrade() -> None:
    # 菜单归位属于数据修复，不做破坏性回滚
    pass
