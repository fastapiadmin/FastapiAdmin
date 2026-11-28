"""task orchestration canvas: tables + hide approval-only menus

Revision ID: d1e2f3a4b5c6
Revises: 9f8e7d6c5b4a
Create Date: 2026-11-29 06:00:00.000000

流程编排从审批配置器切换为 Vue Flow 任务编排：
- 新建 task_orchestration（画布定义）与 task_orchestration_run（执行记录）；
- 隐藏审批中心/流程监控/流程详情/流程设计旧菜单，保留数据与路由，不做破坏性删除。
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

from app.core.base_model import JSONType

revision: str = "d1e2f3a4b5c6"
down_revision: str | None = "9f8e7d6c5b4a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_APPROVAL_MENUS = (
    "workflow-menu-inbox",
    "workflow-menu-monitor-page",
    "workflow-menu-detail",
    "workflow-menu-design",
)


def upgrade() -> None:
    op.create_table(
        "task_orchestration",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True, comment="主键ID"),
        sa.Column("uuid", sa.String(64), nullable=False, comment="UUID全局唯一标识"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("name", sa.String(64), nullable=False, comment="编排名称"),
        sa.Column("description", sa.Text(), nullable=True, comment="编排说明"),
        sa.Column("graph", JSONType, nullable=False, comment="画布节点与边"),
        sa.Column("status", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("last_run_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_run_status", sa.String(16), nullable=True),
        sa.Column("last_run_id", sa.Integer(), nullable=True),
        sa.Column("rev", sa.Integer(), nullable=False, server_default=sa.text("0")),
        comment="任务编排定义表",
    )
    op.create_index("ix_task_orchestration_uuid", "task_orchestration", ["uuid"], unique=True)
    op.create_index("ix_task_orchestration_name", "task_orchestration", ["name"])
    op.create_index("ix_task_orchestration_status_deleted", "task_orchestration", ["status", "is_deleted"])
    op.create_index("ix_task_orchestration_created_deleted", "task_orchestration", ["created_time", "is_deleted"])

    op.create_table(
        "task_orchestration_run",
        sa.Column("id", sa.Integer(), autoincrement=True, primary_key=True, comment="主键ID"),
        sa.Column("uuid", sa.String(64), nullable=False, comment="UUID全局唯一标识"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("orchestration_id", sa.Integer(), nullable=False, comment="编排ID"),
        sa.Column("orchestration_name", sa.String(64), nullable=False, comment="编排名称快照"),
        sa.Column("status", sa.String(16), nullable=False, server_default="running"),
        sa.Column("node_results", JSONType, nullable=False, comment="节点执行结果"),
        sa.Column("logs", JSONType, nullable=False, comment="运行日志"),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        comment="任务编排执行记录表",
    )
    op.create_index("ix_task_orchestration_run_uuid", "task_orchestration_run", ["uuid"], unique=True)
    op.create_index("ix_task_orchestration_run_orchestration_id", "task_orchestration_run", ["orchestration_id"])
    op.create_index("ix_task_orchestration_run_status_deleted", "task_orchestration_run", ["status", "is_deleted"])
    op.create_index(
        "ix_task_orchestration_run_created_deleted",
        "task_orchestration_run",
        ["created_time", "is_deleted"],
    )

    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    bind.execute(
        menu.update()
        .where(menu.c.uuid.in_(OLD_APPROVAL_MENUS))
        .values(hidden=True, is_hide_tab=True)
    )


def downgrade() -> None:
    if not context.is_offline_mode():
        bind = op.get_bind()
        metadata = sa.MetaData()
        menu = sa.Table("sys_menu", metadata, autoload_with=bind)
        # 只恢复本迁移前可见的两个菜单；详情/设计本来就由上一迁移隐藏
        bind.execute(
            menu.update()
            .where(menu.c.uuid.in_(("workflow-menu-inbox", "workflow-menu-monitor-page")))
            .values(hidden=False, is_hide_tab=False)
        )
    op.drop_index("ix_task_orchestration_run_created_deleted", table_name="task_orchestration_run")
    op.drop_index("ix_task_orchestration_run_status_deleted", table_name="task_orchestration_run")
    op.drop_index("ix_task_orchestration_run_orchestration_id", table_name="task_orchestration_run")
    op.drop_index("ix_task_orchestration_run_uuid", table_name="task_orchestration_run")
    op.drop_table("task_orchestration_run")
    op.drop_index("ix_task_orchestration_created_deleted", table_name="task_orchestration")
    op.drop_index("ix_task_orchestration_status_deleted", table_name="task_orchestration")
    op.drop_index("ix_task_orchestration_name", table_name="task_orchestration")
    op.drop_index("ix_task_orchestration_uuid", table_name="task_orchestration")
    op.drop_table("task_orchestration")
