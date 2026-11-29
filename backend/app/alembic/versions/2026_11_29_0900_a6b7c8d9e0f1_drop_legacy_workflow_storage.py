"""drop legacy workflow/storage tables and pages

Revision ID: a6b7c8d9e0f1
Revises: e4f5a6b7c8d9
Create Date: 2026-11-29 09:00:00

旧审批工作流和 storage 功能已被流程编排/任务节点替代。
保留当前 workflow-menu（流程编排）及其权限按钮；删除旧 inbox/monitor/detail/design 菜单、
角色关联和两张功能的历史业务表。
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op
from sqlalchemy import inspect

revision: str = "a6b7c8d9e0f1"
down_revision: str | None = "e4f5a6b7c8d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_MENU_UUIDS = (
    "workflow-menu-inbox",
    "workflow-menu-monitor-page",
    "workflow-menu-detail",
    "workflow-menu-design",
)

# 子表在前，避免外键阻塞；表不存在时跳过（兼容已手工清理的库）
LEGACY_TABLES = (
    "task_workflow_attachment",
    "task_workflow_event",
    "task_workflow_task",
    "task_workflow_instance",
    "task_workflow_version",
    "task_workflow",
    "task_storage_transfer_step",
    "task_storage_workflow_edge",
    "task_storage_workflow_node",
    "task_storage_transfer",
    "task_storage_workflow",
    "task_storage_node",
)


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    menu_ids = [
        row.id
        for row in bind.execute(
            sa.select(menu.c.id).where(menu.c.uuid.in_(OLD_MENU_UUIDS))
        ).all()
    ]
    if menu_ids:
        bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(menu_ids)))
        bind.execute(menu.delete().where(menu.c.id.in_(menu_ids)))

    inspector = inspect(bind)
    existing = set(inspector.get_table_names())
    if not existing.intersection(LEGACY_TABLES):
        return
    if bind.dialect.name == "mysql":
        bind.execute(sa.text("SET FOREIGN_KEY_CHECKS=0"))
    try:
        for table in LEGACY_TABLES:
            if table in existing:
                suffix = " CASCADE" if bind.dialect.name == "postgresql" else ""
                bind.execute(sa.text(f"DROP TABLE IF EXISTS {table}{suffix}"))
    finally:
        if bind.dialect.name == "mysql":
            bind.execute(sa.text("SET FOREIGN_KEY_CHECKS=1"))


def downgrade() -> None:
    # 历史业务表已废弃，重建无意义
    pass
