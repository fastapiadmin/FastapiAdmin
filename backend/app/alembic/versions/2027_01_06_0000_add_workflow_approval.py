"""add workflow approval records and approve permission

Revision ID: e9f1a2b3c4d5
Revises: c0d1e2f3a4b5
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "e9f1a2b3c4d5"
down_revision: str | None = "c0d1e2f3a4b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def upgrade() -> None:
    op.create_table(
        "task_orchestration_approval",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("orchestration_id", sa.Integer(), nullable=True),
        sa.Column("orchestration_name", sa.String(64), nullable=True),
        sa.Column("run_id", sa.Integer(), nullable=True),
        sa.Column("dbos_workflow_id", sa.String(64), nullable=False),
        sa.Column("node_id", sa.String(64), nullable=False),
        sa.Column("node_label", sa.String(64), nullable=True),
        sa.Column("approved", sa.Boolean(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("operator_id", sa.Integer(), nullable=True),
        sa.Column("operator_name", sa.String(64), nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
    )
    op.create_index("ix_task_orchestration_approval_orchestration_id", "task_orchestration_approval", ["orchestration_id"])
    op.create_index("ix_task_orchestration_approval_run_id", "task_orchestration_approval", ["run_id"])
    op.create_index("ix_task_orchestration_approval_dbos_workflow_id", "task_orchestration_approval", ["dbos_workflow_id"])

    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)

    existing = bind.execute(
        sa.select(menu.c.id).where(menu.c.permission == "module_task:workflow:approve").limit(1)
    ).first()
    if existing:
        return

    workflow_menu = bind.execute(
        sa.select(menu.c.id).where(menu.c.route_name == "Workflow").limit(1)
    ).first()
    if workflow_menu is None:
        workflow_menu = bind.execute(
            sa.select(menu.c.id)
            .where(menu.c.permission == "module_task:workflow:query", menu.c.parent_id.is_(None))
            .limit(1)
        ).first()
    if workflow_menu is None:
        return

    result = bind.execute(
        menu.insert().values(
            uuid="workflow-menu-approve-permission",
            name="审批流程编排",
            type=3,
            order=6,
            permission="module_task:workflow:approve",
            parent_id=workflow_menu.id,
            title="审批",
            scope="web",
            status=0,
            hidden=False,
            keep_alive=True,
            always_show=False,
            affix=False,
            is_iframe=False,
            is_hide_tab=False,
            show_badge=False,
            is_deleted=False,
            created_time=_now(),
            updated_time=_now(),
        )
    )
    approve_id = result.inserted_primary_key[0]
    execute_ids = [
        row.id
        for row in bind.execute(
            sa.select(menu.c.id).where(menu.c.permission == "module_task:workflow:execute")
        ).all()
    ]
    if approve_id and execute_ids:
        role_ids = {
            row.role_id
            for row in bind.execute(
                sa.select(role_menu.c.role_id).where(role_menu.c.menu_id.in_(execute_ids))
            ).all()
        }
        for role_id in role_ids:
            exists = bind.execute(
                sa.select(role_menu.c.role_id).where(
                    role_menu.c.role_id == role_id,
                    role_menu.c.menu_id == approve_id,
                ).limit(1)
            ).first()
            if not exists:
                bind.execute(role_menu.insert().values(role_id=role_id, menu_id=approve_id))


def downgrade() -> None:
    if not context.is_offline_mode():
        bind = op.get_bind()
        metadata = sa.MetaData()
        menu = sa.Table("sys_menu", metadata, autoload_with=bind)
        role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
        root = bind.execute(
            sa.select(menu.c.id).where(menu.c.uuid == "workflow-menu-approve-permission").limit(1)
        ).first()
        if root:
            bind.execute(role_menu.delete().where(role_menu.c.menu_id == root.id))
            bind.execute(menu.delete().where(menu.c.id == root.id))
    op.drop_table("task_orchestration_approval")
