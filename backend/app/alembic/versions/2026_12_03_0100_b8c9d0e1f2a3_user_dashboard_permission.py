"""grant dashboard permission to default USER role

Revision ID: b8c9d0e1f2a3
Revises: f1a2b3c4d5e6
Create Date: 2026-12-03 01:00:00

OAuth/手机号自动注册默认授予 USER 角色。工作台接口需要
module_monitor:dashboard:query，但该权限没有对应菜单，导致新用户登录后 403。
这里补一个隐藏按钮权限并只授予 USER，不影响管理员角色。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8c9d0e1f2a3"
down_revision: str | None = "f1a2b3c4d5e6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    role = sa.Table("sys_role", metadata, autoload_with=bind)

    parent_id = bind.execute(
        sa.select(menu.c.id).where(
            menu.c.route_path == "/monitor",
            menu.c.scope == "web",
            menu.c.is_deleted.is_(False),
        ).limit(1)
    ).scalar()
    if parent_id is None:
        return

    menu_id = bind.execute(
        sa.select(menu.c.id).where(
            menu.c.permission == "module_monitor:dashboard:query",
            menu.c.is_deleted.is_(False),
        ).limit(1)
    ).scalar()
    if menu_id is None:
        result = bind.execute(
            menu.insert().values(
                name="工作台统计",
                title="工作台统计",
                type=3,
                order=0,
                permission="module_monitor:dashboard:query",
                icon=None,
                route_name=None,
                route_path=None,
                component_path=None,
                redirect=None,
                hidden=True,
                keep_alive=True,
                always_show=False,
                params=None,
                affix=False,
                link=None,
                is_iframe=False,
                is_hide_tab=False,
                active_path=None,
                show_badge=False,
                show_text_badge=None,
                scope="web",
                status=0,
                description="工作台统计按钮权限",
                parent_id=parent_id,
                uuid="monitor-button-dashboard-query",
                is_deleted=False,
                created_time=sa.func.now(),
                updated_time=sa.func.now(),
            )
        )
        menu_id = int(result.inserted_primary_key[0])

    role_id = bind.execute(
        sa.select(role.c.id).where(role.c.code == "USER", role.c.is_deleted.is_(False)).limit(1)
    ).scalar()
    if role_id is None:
        return
    exists = bind.execute(
        sa.select(role_menu.c.role_id).where(
            role_menu.c.role_id == role_id,
            role_menu.c.menu_id == menu_id,
        )
    ).scalar()
    if exists is None:
        bind.execute(role_menu.insert().values(role_id=role_id, menu_id=menu_id))


def downgrade() -> None:
    # 权限数据修复不可逆；保留空实现
    pass
