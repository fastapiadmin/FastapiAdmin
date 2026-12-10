"""AI 智能体中心

Revision ID: c6d7e8f9a0b1
Revises: b4c5d6e7f8a9
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

revision: str = "c6d7e8f9a0b1"
down_revision: str | None = "b4c5d6e7f8a9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

def _base_cols() -> list[sa.Column]:
    """每次建表返回新的 Column 对象，不能跨表复用。"""
    return [
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(length=64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_id", sa.Integer(), nullable=True),
        sa.Column("updated_id", sa.Integer(), nullable=True),
        sa.Column("deleted_id", sa.Integer(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "ai_agent_definition",
        *_base_cols(),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("llm_config", sa.JSON(), nullable=True),
        sa.Column("tool_keys", sa.JSON(), nullable=True),
        sa.Column("skill_codes", sa.JSON(), nullable=True),
        sa.Column("visibility", sa.String(16), nullable=False, server_default="public"),
        sa.Column("role_ids", sa.JSON(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=True),
        sa.Column("status", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ai_agent_definition_code", "ai_agent_definition", ["code"])
    op.create_index("ix_ai_agent_definition_dept_id", "ai_agent_definition", ["dept_id"])
    op.create_index("ix_ai_agent_definition_status_deleted", "ai_agent_definition", ["status", "is_deleted"])
    op.create_index("ix_ai_agent_definition_created_deleted", "ai_agent_definition", ["created_time", "is_deleted"])

    op.create_table(
        "ai_team_definition",
        *_base_cols(),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("mode", sa.String(16), nullable=False, server_default="coordinate"),
        sa.Column("member_codes", sa.JSON(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("dept_id", sa.Integer(), nullable=True),
        sa.Column("max_iterations", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("enable_planning", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("enable_reflection", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("max_reflections", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("status", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ai_team_definition_code", "ai_team_definition", ["code"])
    op.create_index("ix_ai_team_definition_dept_id", "ai_team_definition", ["dept_id"])
    op.create_index("ix_ai_team_definition_status_deleted", "ai_team_definition", ["status", "is_deleted"])
    op.create_index("ix_ai_team_definition_created_deleted", "ai_team_definition", ["created_time", "is_deleted"])

    op.create_table(
        "ai_skill_definition",
        *_base_cols(),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("code", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=False),
        sa.Column("status", sa.Integer(), nullable=False, server_default="0"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("uuid"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_ai_skill_definition_code", "ai_skill_definition", ["code"])
    op.create_index("ix_ai_skill_definition_status_deleted", "ai_skill_definition", ["status", "is_deleted"])
    op.create_index("ix_ai_skill_definition_created_deleted", "ai_skill_definition", ["created_time", "is_deleted"])

    if context.is_offline_mode():
        return
    bind = op.get_bind()
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    task_parent = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE route_name = 'Task' AND type = 1 LIMIT 1")
    ).scalar()
    if task_parent is None:
        return
    exists = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE route_name = 'AiAgentCenter' LIMIT 1")
    ).scalar()
    if exists:
        return
    bind.execute(
        menu.insert().values(
            uuid="ai-agent-center-menu",
            name="AI 智能体中心",
            type=2,
            order=30,
            permission="module_task:ai:agent:query",
            icon="ri:robot-2-line",
            is_deleted=False,
            created_time=datetime.now(UTC),
            updated_time=datetime.now(UTC),
            route_name="AiAgentCenter",
            route_path="ai/agent",
            component_path="module_task/ai/agent/index",
            title="AI 智能体中心",
            parent_id=task_parent,
            status=0,
            scope="web",
            hidden=False,
            keep_alive=True,
            always_show=False,
            affix=False,
            is_iframe=False,
            is_hide_tab=False,
            show_badge=False,
            description="智能体、智能团队与技能配置",
        )
    )
    menu_id = bind.execute(
        sa.text("SELECT id FROM sys_menu WHERE route_name = 'AiAgentCenter' LIMIT 1")
    ).scalar()
    buttons = [
        ("ai-agent-query", "查询智能体", "module_task:ai:agent:query"),
        ("ai-agent-create", "新增智能体", "module_task:ai:agent:create"),
        ("ai-agent-update", "编辑智能体", "module_task:ai:agent:update"),
        ("ai-agent-delete", "删除智能体", "module_task:ai:agent:delete"),
        ("ai-team-query", "查询团队", "module_task:ai:team:query"),
        ("ai-team-create", "新增团队", "module_task:ai:team:create"),
        ("ai-team-update", "编辑团队", "module_task:ai:team:update"),
        ("ai-team-delete", "删除团队", "module_task:ai:team:delete"),
        ("ai-team-run", "运行团队", "module_task:ai:team:run"),
        ("ai-skill-query", "查询技能", "module_task:ai:skill:query"),
        ("ai-skill-create", "新增技能", "module_task:ai:skill:create"),
        ("ai-skill-update", "编辑技能", "module_task:ai:skill:update"),
        ("ai-skill-delete", "删除技能", "module_task:ai:skill:delete"),
    ]
    for uuid, name, permission in buttons:
        bind.execute(
            menu.insert().values(
                uuid=uuid,
                name=name,
                type=3,
                order=999,
                permission=permission,
                parent_id=menu_id,
                is_deleted=False,
                created_time=datetime.now(UTC),
                updated_time=datetime.now(UTC),
                status=0,
                scope="web",
                hidden=False,
                keep_alive=True,
                always_show=False,
                affix=False,
                is_iframe=False,
                is_hide_tab=False,
                show_badge=False,
            )
        )


def downgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    bind.execute(sa.text("DELETE FROM sys_menu WHERE uuid LIKE 'ai-agent-%' OR uuid LIKE 'ai-team-%' OR uuid LIKE 'ai-skill-%'"))
    bind.execute(sa.text("DELETE FROM sys_menu WHERE route_name = 'AiAgentCenter'"))
    op.drop_table("ai_skill_definition")
    op.drop_table("ai_team_definition")
    op.drop_table("ai_agent_definition")
