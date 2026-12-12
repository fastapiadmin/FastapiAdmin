"""按名称回填工单按钮权限（兼容不同环境 ID/UUID）

Revision ID: f7a8b9c0d1e2
Revises: e6f7a8b9c0d1
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "f7a8b9c0d1e2"
down_revision: str | None = "e6f7a8b9c0d1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PAIRS = {
    "查看工单管理页面": "module_system:ticket:view",
    "查询工单管理": "module_system:ticket:query",
    "筛选工单管理": "module_system:ticket:search",
    "提交工单": "module_system:ticket:create",
    "处理工单": "module_system:ticket:update",
    "删除工单": "module_system:ticket:delete",
    "导出工单": "module_system:ticket:export",
    "工单评论": "module_system:ticket:comment",
}


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    for name, permission in PAIRS.items():
        bind.execute(
            sa.text(
                "UPDATE sys_menu SET permission=:p WHERE type=3 AND name=:n "
                "AND parent_id=(SELECT id FROM (SELECT id FROM sys_menu WHERE route_path='/system/ticket' LIMIT 1) x)"
            ),
            {"p": permission, "n": name},
        )


def downgrade() -> None:
    pass
