"""add task approval center tables and menu

Revision ID: 3da8dca6b3b5
Revises: f4d5e6a7b8c9
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

from app.core.base_model import JSONType

revision: str = "3da8dca6b3b5"
down_revision: str | None = "f4d5e6a7b8c9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_APPROVAL_MENU_UUID = "c2bf06a0-6f80-4e46-a222-8c5eb30cc6b9"
_APPROVAL_VIEW_UUID = "e1b9a30d-e50a-40c1-aa3a-2016fd4680d6"
_APPROVAL_MANAGE_UUID = "c190e2b0-d8c0-4aab-9927-f4e7d1e5b3ff"

_APPROVAL_VIEW = "module_task:approval:view"
_APPROVAL_MANAGE = "module_task:approval:manage"


def _base_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="主键ID"),
        sa.Column("uuid", sa.String(64), nullable=False, comment="UUID全局唯一标识"),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, comment="是否已删除(0:未删除 1:已删除)"),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False, comment="创建时间"),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False, comment="更新时间"),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True, comment="删除时间"),
    ]


def _create_index(table: str, name: str, columns: list[str], unique: bool = False) -> None:
    op.create_index(f"ix_{table}_{name}", table, columns, unique=unique)


def _tables(bind) -> tuple[sa.Table, sa.Table, sa.Table]:
    metadata = sa.MetaData()
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role = sa.Table("sys_role", metadata, autoload_with=bind)
    role_menus = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    return menu, role, role_menus


def _menu_button(
    bind,
    menu: sa.Table,
    *,
    parent_id: int,
    template_id: int,
    uuid: str,
    name: str,
    permission: str,
    order: int,
) -> int:
    row_id = bind.execute(sa.select(menu.c.id).where(menu.c.uuid == uuid)).scalar()
    if row_id:
        return int(row_id)

    template = bind.execute(sa.select(menu).where(menu.c.id == template_id)).mappings().one()
    values = dict(template)
    values.pop("id", None)
    values.update(
        uuid=uuid,
        name=name,
        title=name.removeprefix("查看").removeprefix("管理"),
        parent_id=parent_id,
        type=3,
        icon=None,
        order=order,
        permission=permission,
        access_permission=None,
        route_name=None,
        route_path=None,
        component_path=None,
        description=name,
        updated_time=sa.func.now(),
    )
    bind.execute(menu.insert().values(**values))
    return int(bind.execute(sa.select(menu.c.id).where(menu.c.uuid == uuid)).scalar_one())


def _grant(bind, role_menus: sa.Table, role_id: int, menu_id: int) -> None:
    exists = bind.execute(
        sa.select(role_menus.c.role_id).where(role_menus.c.role_id == role_id, role_menus.c.menu_id == menu_id)
    ).first()
    if not exists:
        bind.execute(role_menus.insert().values(role_id=role_id, menu_id=menu_id))


def upgrade() -> None:
    op.create_table(
        "task_approval_request",
        *_base_columns(),
        sa.Column("template_code", sa.String(32), nullable=False, comment="模板编码"),
        sa.Column("title", sa.String(128), nullable=False, comment="申请标题"),
        sa.Column("applicant_id", sa.Integer(), nullable=False, comment="申请人ID"),
        sa.Column("applicant_name", sa.String(64), nullable=False, comment="申请人名称"),
        sa.Column("dept_id", sa.Integer(), nullable=True, comment="申请人部门ID"),
        sa.Column("payload", JSONType, nullable=False, comment="表单数据"),
        sa.Column("summary", sa.String(512), nullable=False, comment="列表摘要"),
        sa.Column("status", sa.String(20), nullable=False, comment="申请状态"),
        sa.Column("current_step", sa.Integer(), nullable=False, comment="当前审批步骤"),
        sa.Column("total_steps", sa.Integer(), nullable=False, comment="审批步骤总数"),
        sa.Column("result", JSONType, nullable=True, comment="执行结果或失败信息"),
        sa.Column("finished_time", sa.DateTime(timezone=True), nullable=True, comment="完成时间"),
        sa.PrimaryKeyConstraint("id"),
        comment="审批申请单",
    )
    _create_index("task_approval_request", "template_code", ["template_code"])
    _create_index("task_approval_request", "applicant_id", ["applicant_id"])
    _create_index("task_approval_request", "dept_id", ["dept_id"])
    _create_index("task_approval_request", "status", ["status"])
    _create_index("task_approval_request", "created_time", ["created_time"])
    _create_index("task_approval_request", "id", ["id"])
    _create_index("task_approval_request", "is_deleted", ["is_deleted"])
    _create_index("task_approval_request", "uuid", ["uuid"], unique=True)

    op.create_table(
        "task_approval_step",
        *_base_columns(),
        sa.Column("request_id", sa.Integer(), nullable=False, comment="申请单ID"),
        sa.Column("step_no", sa.Integer(), nullable=False, comment="步骤序号"),
        sa.Column("title", sa.String(64), nullable=False, comment="步骤名称"),
        sa.Column("candidate_ids", JSONType, nullable=False, comment="候选审批人ID"),
        sa.Column("status", sa.String(20), nullable=False, comment="步骤状态"),
        sa.Column("handler_id", sa.Integer(), nullable=True, comment="实际处理人ID"),
        sa.Column("handler_name", sa.String(64), nullable=True, comment="实际处理人名称"),
        sa.Column("comment", sa.Text(), nullable=True, comment="审批意见"),
        sa.Column("handled_time", sa.DateTime(timezone=True), nullable=True, comment="处理时间"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("request_id", "step_no", name="uq_task_approval_step_request_step"),
        sa.ForeignKeyConstraint(["request_id"], ["task_approval_request.id"], ondelete="CASCADE"),
        comment="审批步骤",
    )
    _create_index("task_approval_step", "request_id", ["request_id"])
    _create_index("task_approval_step", "created_time", ["created_time"])
    _create_index("task_approval_step", "id", ["id"])
    _create_index("task_approval_step", "is_deleted", ["is_deleted"])
    _create_index("task_approval_step", "uuid", ["uuid"], unique=True)

    op.create_table(
        "task_approval_event",
        *_base_columns(),
        sa.Column("request_id", sa.Integer(), nullable=False, comment="申请单ID"),
        sa.Column("event", sa.String(32), nullable=False, comment="事件类型"),
        sa.Column("operator_id", sa.Integer(), nullable=True, comment="操作人ID"),
        sa.Column("operator_name", sa.String(64), nullable=True, comment="操作人名称"),
        sa.Column("comment", sa.Text(), nullable=True, comment="意见或说明"),
        sa.PrimaryKeyConstraint("id"),
        sa.ForeignKeyConstraint(["request_id"], ["task_approval_request.id"], ondelete="CASCADE"),
        comment="审批申请事件",
    )
    _create_index("task_approval_event", "request_id", ["request_id"])
    _create_index("task_approval_event", "created_time", ["created_time"])
    _create_index("task_approval_event", "id", ["id"])
    _create_index("task_approval_event", "is_deleted", ["is_deleted"])
    _create_index("task_approval_event", "uuid", ["uuid"], unique=True)

    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu, role, role_menus = _tables(bind)

    task_id = bind.execute(sa.select(menu.c.id).where(menu.c.route_name == "Task")).scalar()
    if not task_id:
        return
    approval_id = bind.execute(sa.select(menu.c.id).where(menu.c.route_name == "Approval")).scalar()
    if not approval_id:
        workflow = bind.execute(sa.select(menu).where(menu.c.route_name == "Workflow")).mappings().first()
        if workflow is None:
            return
        values = dict(workflow)
        values.pop("id", None)
        values.update(
            uuid=_APPROVAL_MENU_UUID,
            name="审批中心",
            title="审批中心",
            type=2,
            icon="ri:shield-check-line",
            order=3,
            parent_id=int(task_id),
            permission=None,
            access_permission=_APPROVAL_VIEW,
            route_name="Approval",
            route_path="approval",
            component_path="module_task/approval/index",
            hidden=False,
            always_show=False,
            description="权限变更、敏感操作与任务上线审批",
            updated_time=sa.func.now(),
        )
        bind.execute(menu.insert().values(**values))
        approval_id = bind.execute(sa.select(menu.c.id).where(menu.c.route_name == "Approval")).scalar_one()
    approval_id = int(approval_id)

    workflow_id = bind.execute(sa.select(menu.c.id).where(menu.c.route_name == "Workflow")).scalar()
    if not workflow_id:
        return
    workflow_id = int(workflow_id)
    template_id = bind.execute(
        sa.select(menu.c.id).where(menu.c.parent_id == workflow_id, menu.c.permission == "module_task:workflow:view")
    ).scalar()
    if not template_id:
        return
    template_id = int(template_id)

    view_id = _menu_button(
        bind, menu, parent_id=approval_id, template_id=template_id, uuid=_APPROVAL_VIEW_UUID,
        name="查看审批中心", permission=_APPROVAL_VIEW, order=900,
    )
    manage_id = _menu_button(
        bind, menu, parent_id=approval_id, template_id=template_id, uuid=_APPROVAL_MANAGE_UUID,
        name="管理审批中心", permission=_APPROVAL_MANAGE, order=901,
    )

    roles = bind.execute(sa.select(role.c.id, role.c.code).where(role.c.status == 0)).all()
    for role_id, code in roles:
        _grant(bind, role_menus, int(role_id), approval_id)
        _grant(bind, role_menus, int(role_id), view_id)
        if code in {"SUPER_ADMIN", "ADMIN"}:
            _grant(bind, role_menus, int(role_id), manage_id)


def downgrade() -> None:
    op.drop_table("task_approval_event")
    op.drop_table("task_approval_step")
    op.drop_table("task_approval_request")

    if context.is_offline_mode():
        return
    bind = op.get_bind()
    menu, _role, role_menus = _tables(bind)
    ids = list(
        bind.execute(
            sa.select(menu.c.id).where(menu.c.uuid.in_([_APPROVAL_MENU_UUID, _APPROVAL_VIEW_UUID, _APPROVAL_MANAGE_UUID]))
        ).scalars()
    )
    if ids:
        bind.execute(role_menus.delete().where(role_menus.c.menu_id.in_(ids)))
        bind.execute(menu.delete().where(menu.c.id.in_(ids)))
