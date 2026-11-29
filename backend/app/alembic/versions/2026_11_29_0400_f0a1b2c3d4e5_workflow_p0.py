"""workflow P0: versioned definitions, stable node ids and event log

Revision ID: f0a1b2c3d4e5
Revises: e9f0a1b2c3d4
Create Date: 2026-11-29 04:00:00.000000

迁移分四步：
A. 建新表、扩列（全部 nullable / 有 server_default），旧代码仍可运行；
B. 回填旧 steps → v2 definition + version，实例/任务/事件补齐；
C. 回填完成后加唯一索引（key / node+attempt / request_id）；
D. 权限补授（publish/approve/monitor/manage），旧 execute 角色自动获得 approve。

旧 ``steps`` 列不修改，保证可回滚到旧代码。回填是幂等的：已有 v1 版本/已有事件的实例会跳过。
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import context, op

from app.core.base_model import JSONType
from app.utils.legacy_workflow_definition import (
    convert_linear_steps,
    definition_checksum,
)

revision: str = "f0a1b2c3d4e5"
down_revision: str | None = "e9f0a1b2c3d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def _base_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(length=64), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_time", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_time", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_id", sa.Integer(), nullable=True),
        sa.Column("updated_id", sa.Integer(), nullable=True),
        sa.Column("deleted_id", sa.Integer(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    ]


def upgrade() -> None:
    # ── A. 新表 ────────────────────────────────────────────────────────────
    op.create_table(
        "task_workflow_version",
        *_base_columns(),
        sa.Column("workflow_id", sa.Integer(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("definition", JSONType, nullable=False),
        sa.Column("layout", JSONType, nullable=True),
        sa.Column("checksum", sa.String(length=64), nullable=False),
        sa.Column("change_note", sa.String(length=200), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("published_id", sa.Integer(), nullable=True),
        sa.Column("rev", sa.Integer(), nullable=False, server_default="0"),
        comment="流程版本表",
    )
    op.create_index("ix_task_workflow_version_uuid", "task_workflow_version", ["uuid"], unique=True)
    op.create_index("ix_task_workflow_version_workflow_id", "task_workflow_version", ["workflow_id"])
    op.create_index(
        "uq_task_workflow_version_no",
        "task_workflow_version",
        ["workflow_id", "version"],
        unique=True,
    )
    op.create_index(
        "ix_task_workflow_version_status",
        "task_workflow_version",
        ["workflow_id", "status"],
    )
    op.create_index(
        "ix_task_workflow_version_status_deleted",
        "task_workflow_version",
        ["status", "is_deleted"],
    )
    op.create_index(
        "ix_task_workflow_version_created_deleted",
        "task_workflow_version",
        ["created_time", "is_deleted"],
    )

    op.create_table(
        "task_workflow_event",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(length=64), nullable=False),
        sa.Column("instance_id", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=40), nullable=False),
        sa.Column("node_id", sa.String(length=32), nullable=True),
        sa.Column("task_id", sa.Integer(), nullable=True),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("actor_kind", sa.String(length=8), nullable=False),
        sa.Column("payload", JSONType, nullable=False),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("instance_id", "seq", name="uq_task_workflow_event_seq"),
        comment="流程实例事件表",
    )
    op.create_index("ix_task_workflow_event_uuid", "task_workflow_event", ["uuid"], unique=True)
    op.create_index("ix_task_workflow_event_instance_id", "task_workflow_event", ["instance_id"])
    op.create_index("ix_task_workflow_event_instance", "task_workflow_event", ["instance_id", "id"])
    op.create_index("ix_task_workflow_event_type_time", "task_workflow_event", ["type", "created_time"])

    op.create_table(
        "task_workflow_attachment",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("uuid", sa.String(length=64), nullable=False),
        sa.Column("instance_id", sa.Integer(), nullable=False),
        sa.Column("node_id", sa.String(length=32), nullable=True),
        sa.Column("field_key", sa.String(length=32), nullable=False),
        sa.Column("file_path", sa.String(length=255), nullable=False),
        sa.Column("origin_name", sa.String(length=255), nullable=False),
        sa.Column("size", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("uploader_id", sa.Integer(), nullable=False),
        sa.Column("created_time", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        comment="流程实例附件表",
    )
    op.create_index("ix_task_workflow_attachment_uuid", "task_workflow_attachment", ["uuid"], unique=True)
    op.create_index("ix_task_workflow_attachment_instance", "task_workflow_attachment", ["instance_id"])
    op.create_index("ix_task_workflow_attachment_field", "task_workflow_attachment", ["field_key"])

    # ── A. 扩列（先 nullable / default，回填后再收紧/加唯一索引）──────────────
    for column in (
        sa.Column("key", sa.String(length=64), nullable=True),
        sa.Column("category", sa.String(length=32), nullable=True),
        sa.Column("current_version_id", sa.Integer(), nullable=True),
        sa.Column("starter_scope", JSONType, nullable=True),
        sa.Column("owner_id", sa.Integer(), nullable=True),
        sa.Column("rev", sa.Integer(), nullable=False, server_default="0"),
    ):
        op.add_column("task_workflow", column)

    for column in (
        sa.Column("version_id", sa.Integer(), nullable=True),
        sa.Column("version", sa.Integer(), nullable=True),
        sa.Column("result", sa.String(length=16), nullable=True),
        sa.Column("current_node_id", sa.String(length=32), nullable=True),
        sa.Column("failed_node_id", sa.String(length=32), nullable=True),
        sa.Column("data", JSONType, nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("state_version", sa.Integer(), nullable=False, server_default="0"),
    ):
        op.add_column("task_workflow_instance", column)

    for column in (
        sa.Column("node_id", sa.String(length=32), nullable=True),
        sa.Column("node_name", sa.String(length=64), nullable=True),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("assignee_name", sa.String(length=32), nullable=True),
        sa.Column("actor_id", sa.Integer(), nullable=True),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("overdue_notified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("transfer_from_id", sa.Integer(), nullable=True),
        sa.Column("task_kind", sa.String(length=16), nullable=False, server_default="approval"),
    ):
        op.add_column("task_workflow_task", column)

    op.add_column("sys_dept", sa.Column("leader_id", sa.Integer(), nullable=True))
    op.create_index("ix_sys_dept_leader_id", "sys_dept", ["leader_id"])
    op.create_index("ix_task_workflow_instance_version", "task_workflow_instance", ["version_id"])
    op.create_index(
        "ix_task_workflow_instance_status_updated",
        "task_workflow_instance",
        ["status", "updated_time"],
    )
    op.create_index(
        "ix_task_workflow_task_inbox",
        "task_workflow_task",
        ["assignee_id", "status", "created_time"],
    )
    op.create_index(
        "ix_task_workflow_task_instance_status",
        "task_workflow_task",
        ["instance_id", "status"],
    )
    op.create_index("ix_task_workflow_task_due", "task_workflow_task", ["status", "due_at"])

    if context.is_offline_mode():
        return

    # ── B. 回填 ────────────────────────────────────────────────────────────
    bind = op.get_bind()
    metadata = sa.MetaData()
    workflow = sa.Table("task_workflow", metadata, autoload_with=bind)
    version = sa.Table("task_workflow_version", metadata, autoload_with=bind)
    instance = sa.Table("task_workflow_instance", metadata, autoload_with=bind)
    task = sa.Table("task_workflow_task", metadata, autoload_with=bind)
    event = sa.Table("task_workflow_event", metadata, autoload_with=bind)
    user = sa.Table("sys_user", metadata, autoload_with=bind)

    user_names = {
        row.id: row.name
        for row in bind.execute(sa.select(user.c.id, user.c.name)).all()
        if row.id is not None
    }

    version_by_workflow: dict[int, dict] = {}

    workflows = bind.execute(
        sa.select(workflow).order_by(workflow.c.id.asc())
    ).mappings().all()
    for row in workflows:
        old_steps = row.get("steps") or []
        wf_key = row.get("key") or f"wf_{row['id']}"
        definition = convert_linear_steps(
            old_steps,
            workflow_key=wf_key,
            workflow_name=row.get("name") or f"流程 {row['id']}",
        )
        payload = definition.model_dump(mode="json", by_alias=True)
        checksum = definition_checksum(definition)

        existing = bind.execute(
            sa.select(version.c.id, version.c.definition).where(
                version.c.workflow_id == row["id"],
                version.c.version == 1,
            )
        ).first()
        if existing:
            version_id = existing.id
            definition_payload = existing.definition if isinstance(existing.definition, dict) else payload
        else:
            result = bind.execute(
                version.insert().values(
                    uuid=str(uuid.uuid4()),
                    is_deleted=False,
                    created_time=_now(),
                    updated_time=_now(),
                    created_id=row.get("created_id"),
                    updated_id=row.get("updated_id"),
                    workflow_id=row["id"],
                    version=1,
                    status="published",
                    definition=payload,
                    layout=None,
                    checksum=checksum,
                    change_note="由旧版线性流程迁移",
                    published_at=_now(),
                    published_id=row.get("created_id"),
                    rev=0,
                )
            )
            version_id = result.inserted_primary_key[0]
            definition_payload = payload

        bind.execute(
            workflow.update()
            .where(workflow.c.id == row["id"])
            .values(
                key=wf_key,
                category=row.get("category"),
                current_version_id=version_id,
                starter_scope={"scope": "all"},
                owner_id=row.get("owner_id") or row.get("created_id"),
                rev=0,
            )
        )
        version_by_workflow[row["id"]] = {
            "version_id": version_id,
            "version": 1,
            "definition": definition_payload,
        }

    # 实例回填
    instances = bind.execute(sa.select(instance).order_by(instance.c.id.asc())).mappings().all()
    for row in instances:
        mapped = version_by_workflow.get(row["workflow_id"])
        if not mapped:
            bind.execute(
                instance.update()
                .where(instance.c.id == row["id"])
                .values(
                    status="failed",
                    error_code="MIGRATION_NO_VERSION",
                    error_message="迁移时找不到流程版本",
                    started_at=row.get("created_time"),
                    data=row.get("context") or {},
                    state_version=0,
                )
            )
            continue

        old_steps = row.get("steps") or []
        old_index = int(row.get("current_index") or 0)
        definition = mapped["definition"]
        nodes = definition.get("nodes", [])
        # 旧 steps 的序号映射：条件/审批在原数组中的位置 → v2 节点 id
        node_for_step: dict[int, str] = {}
        for i, _step in enumerate(old_steps):
            for node in nodes:
                if node.get("id") in {f"n_a{i + 1}", f"n_g{i + 1}"}:
                    node_for_step[i] = node["id"]
                    break

        pending = bind.execute(
            sa.select(task.c.step_index)
            .where(task.c.instance_id == row["id"], task.c.status == "pending")
            .order_by(task.c.id.asc())
            .limit(1)
        ).first()
        pending_index = pending.step_index if pending else None

        current_node_id = None
        if pending_index is not None:
            current_node_id = node_for_step.get(pending_index)
        elif old_index < len(old_steps):
            current_node_id = node_for_step.get(old_index)

        old_status = row.get("status") or "running"
        old_error = row.get("error") or ""
        result = None
        error_code = None
        error_message = None
        ended_at = None
        failed_node_id = None
        if old_status == "completed":
            status = "completed"
            result = "approved"
            ended_at = row.get("updated_time")
            current_node_id = None
        elif old_status == "rejected":
            if "条件不满足" in old_error:
                status = "failed"
                error_code = "LEGACY_GUARD_FAILED"
                error_message = old_error
                failed_node_id = current_node_id
                ended_at = row.get("updated_time")
            else:
                status = "rejected"
                result = "rejected"
                ended_at = row.get("updated_time")
        elif old_status == "running":
            if pending_index is None:
                status = "failed"
                error_code = "ORPHAN_RUNNING"
                error_message="旧实例处于 running 但没有 pending 任务"
                failed_node_id = current_node_id
            else:
                status = "running"
        else:
            status = old_status

        bind.execute(
            instance.update()
            .where(instance.c.id == row["id"])
            .values(
                version_id=mapped["version_id"],
                version=mapped["version"],
                status=status,
                result=result,
                current_node_id=current_node_id,
                failed_node_id=failed_node_id,
                data=row.get("context") or {},
                error_code=error_code,
                error_message=error_message,
                started_at=row.get("created_time"),
                ended_at=ended_at,
                state_version=0,
            )
        )

    # 任务回填
    tasks = bind.execute(sa.select(task).order_by(task.c.id.asc())).mappings().all()
    attempt_by_key: dict[tuple[int, str], int] = {}
    for row in tasks:
        step_index = int(row.get("step_index") or 0)
        node_id = f"n_a{step_index + 1}"
        key = (row["instance_id"], node_id)
        attempt = attempt_by_key.get(key, 0) + 1
        attempt_by_key[key] = attempt
        assignee_name = user_names.get(row.get("assignee_id"))
        bind.execute(
            task.update()
            .where(task.c.id == row["id"])
            .values(
                node_id=node_id,
                node_name=row.get("step_name") or "审批",
                attempt=attempt,
                assignee_name=assignee_name,
                actor_id=row.get("created_id") or row.get("assignee_id"),
                task_kind="approval",
            )
        )

    # 事件回填（只补最少可解释轨迹，legacy 标记）
    for row in instances:
        current_instance_id = row["id"]
        existing_event = bind.execute(
            sa.select(event.c.id).where(event.c.instance_id == current_instance_id).limit(1)
        ).first()
        if existing_event:
            continue
        seq = 0

        def append_event(
            event_type: str,
            created_time,
            *,
            node_id: str | None = None,
            task_id: int | None = None,
            actor_id: int | None = None,
            payload: dict | None = None,
            _instance_id: int = current_instance_id,
        ) -> None:
            nonlocal seq
            seq += 1
            bind.execute(
                event.insert().values(
                    uuid=str(uuid.uuid4()),
                    instance_id=_instance_id,
                    seq=seq,
                    type=event_type,
                    node_id=node_id,
                    task_id=task_id,
                    actor_id=actor_id,
                    actor_kind="system",
                    payload=payload or {"legacy": True},
                    created_time=created_time or _now(),
                )
            )

        append_event("instance_started", row.get("created_time"), actor_id=row.get("created_id"))
        instance_tasks = bind.execute(
            sa.select(task).where(task.c.instance_id == current_instance_id).order_by(task.c.id.asc())
        ).mappings().all()
        for task_row in instance_tasks:
            append_event(
                "task_created",
                task_row.get("created_time"),
                node_id=task_row.get("node_id"),
                task_id=task_row["id"],
                actor_id=task_row.get("assignee_id"),
                payload={
                    "node_name": task_row.get("node_name") or task_row.get("step_name"),
                    "assignee_name": task_row.get("assignee_name"),
                    "legacy": True,
                },
            )
            if task_row.get("status") == "approved":
                append_event(
                    "task_approved",
                    task_row.get("acted_at") or task_row.get("updated_time"),
                    node_id=task_row.get("node_id"),
                    task_id=task_row["id"],
                    actor_id=task_row.get("actor_id"),
                    payload={"comment": task_row.get("comment"), "legacy": True},
                )
            elif task_row.get("status") == "rejected":
                append_event(
                    "task_rejected",
                    task_row.get("acted_at") or task_row.get("updated_time"),
                    node_id=task_row.get("node_id"),
                    task_id=task_row["id"],
                    actor_id=task_row.get("actor_id"),
                    payload={"comment": task_row.get("comment"), "legacy": True},
                )
        old_status = row.get("status")
        if old_status == "completed":
            append_event("instance_completed", row.get("updated_time"), payload={"legacy": True})
        elif old_status == "rejected" and "条件不满足" in (row.get("error") or ""):
            append_event(
                "instance_failed",
                row.get("updated_time"),
                payload={"legacy": True, "error_code": "LEGACY_GUARD_FAILED"},
            )
        elif old_status == "rejected":
            append_event("instance_rejected", row.get("updated_time"), payload={"legacy": True})

    # ── C. 唯一索引（回填完成后）──────────────────────────────────────────
    op.create_index("uq_task_workflow_key", "task_workflow", ["key"], unique=True)
    op.create_index(
        "uq_task_workflow_task_node_attempt",
        "task_workflow_task",
        ["instance_id", "node_id", "attempt"],
        unique=True,
    )
    op.create_index(
        "uq_task_workflow_instance_request",
        "task_workflow_instance",
        ["workflow_id", "created_id", "request_id"],
        unique=True,
    )

    # ── D. 权限补授 ────────────────────────────────────────────────────────
    menu = sa.Table("sys_menu", metadata, autoload_with=bind)
    role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
    workflow_menu = bind.execute(
        sa.select(menu).where(menu.c.uuid == "workflow-menu").limit(1)
    ).mappings().first()
    if workflow_menu is None:
        workflow_menu = bind.execute(
            sa.select(menu)
            .where(menu.c.permission == "module_task:workflow:query", menu.c.parent_id.is_(None))
            .limit(1)
        ).mappings().first()

    if workflow_menu is not None:
        parent_id = workflow_menu["id"]
        permission_specs = [
            ("workflow-menu-publish", "发布", 7, "module_task:workflow:publish"),
            ("workflow-menu-approve", "审批", 8, "module_task:workflow:approve"),
            ("workflow-menu-monitor", "监控", 9, "module_task:workflow:monitor"),
            ("workflow-menu-manage", "处置", 10, "module_task:workflow:manage"),
        ]
        menu_ids: dict[str, int] = {}
        for menu_uuid, name, order, permission in permission_specs:
            existing = bind.execute(
                sa.select(menu.c.id).where(menu.c.uuid == menu_uuid).limit(1)
            ).first()
            if existing:
                menu_ids[permission] = existing.id
                continue
            result = bind.execute(
                menu.insert().values(
                    uuid=menu_uuid,
                    name=name,
                    type=3,
                    order=order,
                    permission=permission,
                    parent_id=parent_id,
                    title=name,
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
            menu_ids[permission] = result.inserted_primary_key[0]

        approve_id = menu_ids.get("module_task:workflow:approve")
        execute_rows = bind.execute(
            sa.select(menu.c.id).where(menu.c.permission == "module_task:workflow:execute")
        ).all()
        if approve_id and execute_rows:
            execute_ids = [row.id for row in execute_rows]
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
    bind = op.get_bind()
    metadata = sa.MetaData()
    if not context.is_offline_mode():
        menu = sa.Table("sys_menu", metadata, autoload_with=bind)
        role_menu = sa.Table("sys_role_menus", metadata, autoload_with=bind)
        menu_ids = [
            row.id
            for row in bind.execute(
                sa.select(menu.c.id).where(menu.c.uuid.like("workflow-menu-%"))
            ).all()
        ]
        if menu_ids:
            bind.execute(role_menu.delete().where(role_menu.c.menu_id.in_(menu_ids)))
            bind.execute(menu.delete().where(menu.c.id.in_(menu_ids)))

    op.drop_index("ix_sys_dept_leader_id", table_name="sys_dept")
    op.drop_column("sys_dept", "leader_id")

    for index_name, table_name in (
        ("uq_task_workflow_instance_request", "task_workflow_instance"),
        ("uq_task_workflow_task_node_attempt", "task_workflow_task"),
        ("uq_task_workflow_key", "task_workflow"),
        ("ix_task_workflow_task_due", "task_workflow_task"),
        ("ix_task_workflow_task_instance_status", "task_workflow_task"),
        ("ix_task_workflow_task_inbox", "task_workflow_task"),
        ("ix_task_workflow_instance_status_updated", "task_workflow_instance"),
        ("ix_task_workflow_instance_version", "task_workflow_instance"),
    ):
        op.drop_index(index_name, table_name=table_name)

    for column in (
        "task_kind",
        "transfer_from_id",
        "overdue_notified_at",
        "due_at",
        "actor_id",
        "assignee_name",
        "attempt",
        "node_name",
        "node_id",
    ):
        op.drop_column("task_workflow_task", column)
    for column in (
        "state_version",
        "due_at",
        "ended_at",
        "started_at",
        "request_id",
        "error_message",
        "error_code",
        "data",
        "failed_node_id",
        "current_node_id",
        "result",
        "version",
        "version_id",
    ):
        op.drop_column("task_workflow_instance", column)
    for column in ("rev", "owner_id", "starter_scope", "current_version_id", "category", "key"):
        op.drop_column("task_workflow", column)

    op.drop_table("task_workflow_attachment")
    op.drop_table("task_workflow_event")
    op.drop_table("task_workflow_version")
