"""merge cronjob monitor and node menus

Revision ID: e9f0a1b2c3d4
Revises: d8e9f0a1b2c3
Create Date: 2026-11-29 01:30:00
"""

import sqlalchemy as sa
from alembic import op

revision = "e9f0a1b2c3d4"
down_revision = "d8e9f0a1b2c3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text(
            """
            UPDATE sys_menu
            SET type = 2,
                component_path = 'module_task/cronjob/index',
                permission = NULL,
                redirect = NULL,
                always_show = FALSE,
                description = '调度器与任务节点',
                updated_time = NOW()
            WHERE route_name = 'Cronjob'
            """
        )
    )
    # 把两个子菜单下的按钮权限挂到“定时任务”下，避免删除子菜单后权限丢失。
    # 这里用普通 SELECT/UPDATE/DELETE，避免 MySQL 的 UPDATE JOIN / DELETE JOIN 语法。
    bind = op.get_bind()
    cronjob_id = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE route_name = 'Cronjob' LIMIT 1")
    ).scalar()
    if cronjob_id is not None:
        rows = bind.execute(
            sa.text(
                "SELECT id, name, title, permission FROM sys_menu "
                "WHERE parent_id = :parent_id AND route_name IN ('Job', 'Node')"
            ),
            {"parent_id": cronjob_id},
        ).all()
        child_ids = [int(row.id) for row in rows]
        for row in rows:
            prefix = "调度器-" if (row.permission or "").startswith("module_task:cronjob:job:") else "节点-"
            bind.execute(
                sa.text(
                    "UPDATE sys_menu SET parent_id = :parent_id, name = :name, title = :title, "
                    "updated_time = CURRENT_TIMESTAMP WHERE id = :id"
                ),
                {
                    "parent_id": cronjob_id,
                    "name": f"{prefix}{row.name}",
                    "title": f"{prefix}{row.title}",
                    "id": row.id,
                },
            )
        # 去掉两个旧路由菜单本身及其角色关联。
        if child_ids:
            bind.execute(
                sa.text("DELETE FROM sys_role_menus WHERE menu_id IN :ids").bindparams(
                    sa.bindparam("ids", expanding=True)
                ),
                {"ids": child_ids},
            )
            bind.execute(
                sa.text("DELETE FROM sys_menu WHERE id IN :ids").bindparams(
                    sa.bindparam("ids", expanding=True)
                ),
                {"ids": child_ids},
            )


def downgrade() -> None:
    # 只恢复父菜单形态，子菜单需人工重建。
    op.execute(
        sa.text(
            """
            UPDATE sys_menu
            SET type = 1,
                component_path = NULL,
                permission = NULL,
                redirect = '/task/cronjob/job',
                always_show = TRUE,
                description = 'APScheduler 调度器与任务节点',
                updated_time = NOW()
            WHERE route_name = 'Cronjob'
            """
        )
    )
