"""AI 模块迁移到任务管理

Revision ID: d7e8f9a0b1c2
Revises: c9f0e1a2b3c4
Create Date: 2026-12-05

将 AI 智能助手 / AI 会话记录从独立 AI 管理菜单迁移到任务管理，
同时把权限前缀统一为 module_task:ai:chat:*，接口迁移到 /task/ai/chat/*。
"""
from collections.abc import Sequence

from alembic import op

revision: str = "d7e8f9a0b1c2"
down_revision: str | None = "c9f0e1a2b3c4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE sys_menu
        SET permission = replace(permission, 'module_ai:', 'module_task:ai:')
        WHERE permission LIKE 'module_ai:%'
        """
    )
    op.execute(
        """
        UPDATE sys_menu
        SET parent_id = (SELECT id FROM (SELECT id FROM sys_menu WHERE route_name = 'Task' AND type = 1 LIMIT 1) AS task_parent),
            route_path = 'ai/chat',
            component_path = 'module_task/ai/chat/index',
            hidden=true
        WHERE route_name = 'Chat'
        """
    )
    op.execute(
        """
        UPDATE sys_menu
        SET parent_id = (SELECT id FROM (SELECT id FROM sys_menu WHERE route_name = 'Task' AND type = 1 LIMIT 1) AS task_parent),
            route_path = 'ai/memory',
            component_path = 'module_task/ai/memory/index',
            hidden=false
        WHERE route_name = 'Memory'
        """
    )
    op.execute(
        """
        DELETE FROM sys_role_menus
        WHERE menu_id IN (SELECT id FROM sys_menu WHERE route_name = 'AI' AND type = 1)
        """
    )
    op.execute("DELETE FROM sys_menu WHERE route_name = 'AI' AND type = 1")


def downgrade() -> None:
    # 仅恢复菜单归属/路径与权限前缀；不重建已删除的 AI 管理父菜单。
    op.execute(
        """
        UPDATE sys_menu
        SET permission = replace(permission, 'module_task:ai:', 'module_ai:')
        WHERE permission LIKE 'module_task:ai:%'
        """
    )
    op.execute(
        """
        UPDATE sys_menu
        SET route_path = 'chat',
            component_path = 'module_ai/chat/index',
            hidden=false
        WHERE route_name = 'Chat'
        """
    )
    op.execute(
        """
        UPDATE sys_menu
        SET route_path = 'memory',
            component_path = 'module_ai/memory/index'
        WHERE route_name = 'Memory'
        """
    )
