"""AI Workflow 定义与菜单

Revision ID: e1f2a3b4c5d8
Revises: d1e2f3a4b5c7
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "e1f2a3b4c5d8"
down_revision: str | None = "d1e2f3a4b5c7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

PREFIX = "module_task:ai:workflow"


def _cols():
    return [
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_id", sa.Integer(), nullable=True),
        sa.Column("updated_id", sa.Integer(), nullable=True),
        sa.Column("deleted_id", sa.Integer(), nullable=True),
    ]


def _button(bind, menu, parent_id, *, uuid, name, permission, order):
    exists = bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid=:uuid"), {"uuid": uuid}).scalar()
    if exists:
        return int(exists)
    bind.execute(menu.insert().values(
        uuid=uuid, name=name, type=3, order=order, permission=permission,
        parent_id=parent_id, is_deleted=False, created_time=datetime.now(UTC),
        updated_time=datetime.now(UTC), status=0, scope="web", hidden=False,
        keep_alive=True, always_show=False, affix=False, is_iframe=False,
        is_hide_tab=False, show_badge=False,
    ))
    return int(bind.execute(sa.text("SELECT id FROM sys_menu WHERE uuid=:uuid"), {"uuid": uuid}).scalar())


def upgrade() -> None:
    op.create_table(
        "ai_workflow_definition",
        *_cols(),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("steps", sa.JSON(), nullable=True),
        sa.Column("status", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ai_workflow_definition_code", "ai_workflow_definition", ["code"])
    op.create_index("ix_ai_workflow_definition_status_deleted", "ai_workflow_definition", ["status", "is_deleted"])
    op.create_index("ix_ai_workflow_definition_created_deleted", "ai_workflow_definition", ["created_time", "is_deleted"])
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu = sa.Table("sys_menu", sa.MetaData(), autoload_with=bind)
    task_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='Task' LIMIT 1")).scalar()
    if not task_id:
        return
    menu_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='AiWorkflowCenter' LIMIT 1")).scalar()
    if not menu_id:
        bind.execute(menu.insert().values(
            uuid="ai-workflow-center-menu", name="AI Workflow", type=2, order=38,
            permission=None, access_permission=f"{PREFIX}:view", icon="ri:flow-chart",
            route_name="AiWorkflowCenter", route_path="ai/workflow",
            component_path="module_task/ai/workflow/index", title="AI Workflow",
            parent_id=int(task_id), is_deleted=False, created_time=datetime.now(UTC),
            updated_time=datetime.now(UTC), status=0, scope="web", hidden=False,
            keep_alive=True, always_show=False, affix=False, is_iframe=False,
            is_hide_tab=False, show_badge=False, description="AI Workflow 定义与顺序执行",
        ))
        menu_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='AiWorkflowCenter' LIMIT 1")).scalar()
    menu_id = int(menu_id)
    for action, name, order in (
        ("view", "查看页面", 900), ("query", "查询", 901), ("search", "查询筛选", 902),
        ("create", "新增", 903), ("update", "编辑", 904), ("delete", "删除", 905),
    ):
        _button(bind, menu, menu_id, uuid=f"ai-workflow-page-{action}", name=name, permission=f"{PREFIX}:{action}", order=order)
    # 已有 AI 中心角色可看到新页面
    agent_menu = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='AiAgentCenter' LIMIT 1")).scalar()
    if agent_menu:
        roles = [int(row[0]) for row in bind.execute(sa.text("SELECT role_id FROM sys_role_menus WHERE menu_id=:m"), {"m": int(agent_menu)}).all()]
        for role_id in roles:
            for mid in [menu_id] + [int(row[0]) for row in bind.execute(sa.text("SELECT id FROM sys_menu WHERE parent_id=:m"), {"m": menu_id}).all()]:
                bind.execute(sa.text(
                    "INSERT INTO sys_role_menus (role_id, menu_id) SELECT :r, :m WHERE NOT EXISTS "
                    "(SELECT 1 FROM sys_role_menus WHERE role_id=:r AND menu_id=:m)"
                ), {"r": role_id, "m": mid})


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    row = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='AiWorkflowCenter' LIMIT 1")).scalar()
    if row:
        bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id IN (SELECT id FROM sys_menu WHERE parent_id=:m OR id=:m)"), {"m": int(row)})
        bind.execute(sa.text("DELETE FROM sys_menu WHERE parent_id=:m OR id=:m"), {"m": int(row)})
    op.drop_table("ai_workflow_definition")
