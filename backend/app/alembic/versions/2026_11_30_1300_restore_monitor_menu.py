"""restore structured monitor menu

Revision ID: d9e0f1a2b3c4
Revises: c8d9e0f1a2b3
Create Date: 2026-11-30 13:00:00

监控页面使用静态路由，但菜单管理仍需要结构化数据：监控管理 -> 三个页面。
按钮权限必须挂在对应页面下，不能作为根级菜单。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d9e0f1a2b3c4"
down_revision: str | None = "c8d9e0f1a2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _get_or_create(bind, menu, *, uuid: str, route_name: str | None, values: dict) -> int:
    row = bind.execute(
        sa.select(menu.c.id).where(menu.c.uuid == uuid)
    ).scalar()
    if row is None and route_name:
        row = bind.execute(
            sa.select(menu.c.id).where(
                menu.c.route_name == route_name,
                menu.c.scope == "web",
                menu.c.is_deleted.is_(False),
            ).limit(1)
        ).scalar()
    if row is not None:
        return int(row)
    values = {
        **values,
        "uuid": uuid,
        "is_deleted": False,
        "created_time": sa.func.now(),
        "updated_time": sa.func.now(),
    }
    result = bind.execute(menu.insert().values(**values))
    return int(result.inserted_primary_key[0])


def upgrade() -> None:
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    role = sa.Table("sys_role", metadata, autoload_with=bind)

    parent_id = _get_or_create(
        bind,
        menu,
        uuid="monitor-menu",
        route_name="Monitor",
        values={
            "name": "监控管理", "title": "监控管理", "type": 1, "order": 2,
            "permission": None, "icon": "ri:computer-line", "route_name": "Monitor",
            "route_path": "/monitor", "component_path": None, "redirect": "/monitor/online",
            "hidden": False, "keep_alive": True, "always_show": True, "params": None,
            "affix": False, "link": None, "is_iframe": False, "is_hide_tab": False,
            "active_path": None, "show_badge": False, "show_text_badge": None,
            "scope": "web", "status": 0, "description": "监控管理", "parent_id": None,
        },
    )

    pages = [
        ("monitor-menu-online", "MonitorOnline", "在线用户", 1, "module_monitor:online:query", "online", "module_monitor/online/index", "ri:customer-service-2-line"),
        ("monitor-menu-server", "MonitorServer", "服务器监控", 2, "module_monitor:server:query", "server", "module_monitor/server/index", "ri:dashboard-3-line"),
        ("monitor-menu-cache", "MonitorCache", "缓存监控", 3, "module_monitor:cache:query", "cache", "module_monitor/cache/index", "ri:timer-flash-line"),
    ]
    page_ids: dict[str, int] = {}
    for uid, route_name, title, order, permission, path, component, icon in pages:
        page_ids[uid] = _get_or_create(
            bind,
            menu,
            uuid=uid,
            route_name=route_name,
            values={
                "name": title, "title": title, "type": 2, "order": order,
                "permission": permission, "icon": icon, "route_name": route_name,
                "route_path": path, "component_path": component, "redirect": None,
                "hidden": False, "keep_alive": True, "always_show": False, "params": None,
                "affix": False, "link": None, "is_iframe": False, "is_hide_tab": False,
                "active_path": None, "show_badge": False, "show_text_badge": None,
                "scope": "web", "status": 0, "description": title, "parent_id": parent_id,
            },
        )

    buttons = [
        ("monitor-button-online-delete", "强制下线", "module_monitor:online:delete", page_ids["monitor-menu-online"], 1),
        ("monitor-button-cache-delete", "清除缓存", "module_monitor:cache:delete", page_ids["monitor-menu-cache"], 1),
        ("monitor-button-cache-detail", "详情", "module_monitor:cache:detail", page_ids["monitor-menu-cache"], 2),
    ]
    for uid, title, permission, pid, order in buttons:
        _get_or_create(
            bind,
            menu,
            uuid=uid,
            route_name=None,
            values={
                "name": title, "title": title, "type": 3, "order": order,
                "permission": permission, "icon": None, "route_name": None,
                "route_path": None, "component_path": None, "redirect": None,
                "hidden": False, "keep_alive": True, "always_show": False, "params": None,
                "affix": False, "link": None, "is_iframe": False, "is_hide_tab": False,
                "active_path": None, "show_badge": False, "show_text_badge": None,
                "scope": "web", "status": 0, "description": title, "parent_id": pid,
            },
        )

    # 监控页原先由静态壳层对所有角色可见；恢复页面菜单后同步保留该可见性。
    role_ids = [row.id for row in bind.execute(
        sa.select(role.c.id).where(role.c.status == 0, role.c.is_deleted.is_(False))
    ).all()]
    visible_ids = [parent_id, *page_ids.values()]
    for role_id in role_ids:
        for menu_id in visible_ids:
            exists = bind.execute(
                sa.select(role_menu.c.role_id).where(
                    role_menu.c.role_id == role_id,
                    role_menu.c.menu_id == menu_id,
                )
            ).scalar()
            if exists is None:
                bind.execute(role_menu.insert().values(role_id=role_id, menu_id=menu_id))


def downgrade() -> None:
    # 菜单数据修复不可逆；保留空实现
    pass
