"""workflow P0 menus: library, detail, design, inbox, monitor

Revision ID: a1b2c3d4e5f6
Revises: f0a1b2c3d4e5
Create Date: 2026-11-29 05:00:00.000000

只做菜单与授权，不碰业务表。新页面：审批中心 / 流程监控，
以及两个隐藏路由（流程详情、流程设计器）。
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "9f8e7d6c5b4a"
down_revision: str | None = "f0a1b2c3d4e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _now() -> datetime:
    return datetime.now(UTC)


MENUS = [
    {
        "uuid": "workflow-menu-inbox",
        "name": "审批中心",
        "route_name": "WorkflowInbox",
        "route_path": "workflow/inbox",
        "component_path": "module_task/workflow/inbox/index",
        "permission": "module_task:workflow:query",
        "icon": "ri:inbox-archive-line",
        "order": 3,
        "hidden": False,
        "is_hide_tab": False,
        "title": "审批中心",
        "description": "待我审批、我发起的、我处理过的",
    },
    {
        "uuid": "workflow-menu-monitor-page",
        "name": "流程监控",
        "route_name": "WorkflowMonitor",
        "route_path": "workflow/monitor",
        "component_path": "module_task/workflow/monitor/index",
        "permission": "module_task:workflow:monitor",
        "icon": "ri:line-chart-line",
        "order": 4,
        "hidden": False,
        "is_hide_tab": False,
        "title": "流程监控",
        "description": "全部实例、异常与干预",
    },
    {
        "uuid": "workflow-menu-detail",
        "name": "流程详情",
        "route_name": "WorkflowDetail",
        "route_path": "workflow/detail",
        "component_path": "module_task/workflow/detail/index",
        "permission": "module_task:workflow:query",
        "icon": "ri:file-list-3-line",
        "order": 90,
        "hidden": True,
        "is_hide_tab": True,
        "title": "流程详情",
        "description": "流程版本、健康度与最近实例",
    },
    {
        "uuid": "workflow-menu-design",
        "name": "流程设计",
        "route_name": "WorkflowDesign",
        "route_path": "workflow/design",
        "component_path": "module_task/workflow/design/index",
        "permission": "module_task:workflow:update",
        "icon": "ri:edit-2-line",
        "order": 91,
        "hidden": True,
        "is_hide_tab": True,
        "title": "流程设计器",
        "description": "字段契约、审批步骤与发布",
    },
]


def _insert_menu(bind, menu: sa.Table, task_id: int, spec: dict) -> int | None:
    existing = bind.execute(sa.select(menu.c.id).where(menu.c.uuid == spec["uuid"]).limit(1)).first()
    if existing:
        return existing.id
    result = bind.execute(
        menu.insert().values(
            uuid=spec["uuid"],
            name=spec["name"],
            type=2,
            order=spec["order"],
            permission=spec["permission"],
            icon=spec["icon"],
            route_name=spec["route_name"],
            route_path=spec["route_path"],
            component_path=spec["component_path"],
            redirect=None,
            hidden=spec["hidden"],
            keep_alive=True,
            always_show=False,
            title=spec["title"],
            params=None,
            affix=False,
            link=None,
            is_iframe=False,
            is_hide_tab=spec["is_hide_tab"],
            active_path="/task/workflow" if spec["hidden"] else None,
            show_badge=False,
            show_text_badge=None,
            scope="web",
            status=0,
            description=spec["description"],
            parent_id=task_id,
            is_deleted=False,
            created_time=_now(),
            updated_time=_now(),
        )
    )
    return result.inserted_primary_key[0]


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    task_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.route_name == "Task").limit(1)
    ).scalar_one_or_none()
    if task_id is None:
        return

    workflow_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.uuid == "workflow-menu").limit(1)
    ).scalar_one_or_none()

    created: dict[str, int | None] = {}
    for spec in MENUS:
        created[spec["uuid"]] = _insert_menu(bind, menu, task_id, spec)

    # 隐藏详情/设计：跟随能看到流程库的角色，保证路由可达
    if workflow_id:
        role_ids = {
            row.role_id
            for row in bind.execute(
                sa.select(role_menu.c.role_id).where(role_menu.c.menu_id == workflow_id)
            ).all()
        }
        for menu_uuid in (
            "workflow-menu-detail",
            "workflow-menu-design",
            "workflow-menu-inbox",
        ):
            menu_id = created.get(menu_uuid)
            if not menu_id:
                continue
            for role_id in role_ids:
                exists = bind.execute(
                    sa.select(role_menu.c.role_id).where(
                        role_menu.c.role_id == role_id, role_menu.c.menu_id == menu_id
                    ).limit(1)
                ).first()
                if not exists:
                    bind.execute(role_menu.insert().values(role_id=role_id, menu_id=menu_id))

    # 流程监控：只授予已有 monitor 权限的角色（默认超管可见，避免过度授权）
    monitor_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.permission == "module_task:workflow:monitor").limit(1)
    ).scalar_one_or_none()
    monitor_menu_id = created.get("workflow-menu-monitor-page")
    if monitor_id and monitor_menu_id:
        role_ids = {
            row.role_id
            for row in bind.execute(
                sa.select(role_menu.c.role_id).where(role_menu.c.menu_id == monitor_id)
            ).all()
        }
        for role_id in role_ids:
            exists = bind.execute(
                sa.select(role_menu.c.role_id).where(
                    role_menu.c.role_id == role_id, role_menu.c.menu_id == monitor_menu_id
                ).limit(1)
            ).first()
            if not exists:
                bind.execute(role_menu.insert().values(role_id=role_id, menu_id=monitor_menu_id))


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    uuids = [spec["uuid"] for spec in MENUS]
    menu_ids = [
        row.id
        for row in bind.execute(sa.select(menu.c.id).where(menu.c.uuid.in_(uuids))).all()
    ]
    if menu_ids:
        bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(menu_ids)))
        bind.execute(menu.delete().where(menu.c.id.in_(menu_ids)))
