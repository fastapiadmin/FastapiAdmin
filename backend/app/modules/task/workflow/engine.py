"""流程执行引擎（P0）。

执行模型：单令牌沿 ``current_node_id`` 推进；approval 是唯一阻塞点，gate 仅用于
兼容旧版"条件节点"（pass/fail 两条固定出边），end 显式声明 outcome。

并发约定：
- 审批任务先做 ``pending -> approved/rejected/transferred`` 的 CAS，再锁实例行；
- 实例推进、事件 seq、任务 attempt 都在实例行锁内完成；
- 事件与业务状态同事务提交，append-only。
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logger import logger
from app.modules.system.dept.model import DeptModel
from app.modules.system.user.model import UserModel, UserRolesModel

from .definition import (
    ConditionEvalError,
    WorkflowDefinition,
    eval_condition,
)
from .model import (
    WorkflowEventModel,
    WorkflowInstanceModel,
    WorkflowModel,
    WorkflowTaskModel,
    WorkflowVersionModel,
)


class WorkflowEngineError(Exception):
    """引擎业务异常；service 会转成 CustomException。"""

    def __init__(self, code: str, message: str, node_id: str | None = None) -> None:
        self.code = code
        self.message = message
        self.node_id = node_id
        super().__init__(message)


@dataclass(frozen=True)
class Actor:
    id: int
    name: str | None = None
    is_superuser: bool = False
    dept_id: int | None = None


def _now() -> datetime:
    return datetime.now(UTC)


async def append_event(
    db: AsyncSession,
    instance_id: int,
    event_type: str,
    *,
    node_id: str | None = None,
    task_id: int | None = None,
    actor: Actor | None = None,
    actor_kind: str | None = None,
    payload: dict[str, Any] | None = None,
) -> WorkflowEventModel:
    """追加事件；seq 在实例行锁内自增。必须 flush，保证同事务后续 max(seq) 可见。"""
    current = await db.scalar(
        select(func.coalesce(func.max(WorkflowEventModel.seq), 0)).where(
            WorkflowEventModel.instance_id == instance_id
        )
    )
    event = WorkflowEventModel(
        instance_id=instance_id,
        seq=int(current or 0) + 1,
        type=event_type,
        node_id=node_id,
        task_id=task_id,
        actor_id=actor.id if actor else None,
        actor_kind=actor_kind or ("user" if actor else "system"),
        payload=payload or {},
    )
    db.add(event)
    await db.flush()
    return event


async def lock_instance(db: AsyncSession, instance_id: int) -> WorkflowInstanceModel:
    instance = await db.scalar(
        select(WorkflowInstanceModel)
        .where(WorkflowInstanceModel.id == instance_id)
        .with_for_update()
    )
    if instance is None or instance.is_deleted:
        raise WorkflowEngineError("INSTANCE_NOT_FOUND", "流程实例不存在")
    return instance


async def load_definition(db: AsyncSession, version_id: int | None) -> WorkflowDefinition:
    if version_id is None:
        raise WorkflowEngineError("VERSION_NOT_FOUND", "流程实例没有绑定版本")
    version = await db.get(WorkflowVersionModel, version_id)
    if version is None or version.is_deleted:
        raise WorkflowEngineError("VERSION_NOT_FOUND", "流程版本不存在")
    try:
        return WorkflowDefinition.model_validate(version.definition)
    except Exception as exc:  # pragma: no cover - 数据损坏兜底
        raise WorkflowEngineError("VERSION_INVALID", f"流程版本定义损坏: {exc}") from exc


async def _active_user(db: AsyncSession, user_id: int | None) -> UserModel | None:
    if user_id is None:
        return None
    user = await db.get(UserModel, user_id)
    if user is None or user.is_deleted or user.status != 0:
        return None
    return user


async def assert_starter_allowed(
    db: AsyncSession, workflow: WorkflowModel, actor: Actor
) -> None:
    if actor.is_superuser:
        return
    scope = workflow.starter_scope or {"scope": "all"}
    kind = scope.get("scope") or "all"
    if kind == "all":
        return
    if kind == "users":
        if actor.id in {int(item) for item in scope.get("user_ids") or []}:
            return
        raise WorkflowEngineError("STARTER_FORBIDDEN", "你没有发起该流程的权限")
    if kind == "roles":
        allowed = {int(item) for item in scope.get("role_ids") or []}
        if not allowed:
            raise WorkflowEngineError("STARTER_FORBIDDEN", "该流程未配置可发起的角色")
        rows = await db.scalars(
            select(UserRolesModel.role_id).where(UserRolesModel.user_id == actor.id)
        )
        if allowed.intersection({int(role_id) for role_id in rows.all()}):
            return
        raise WorkflowEngineError("STARTER_FORBIDDEN", "你没有发起该流程的权限")
    raise WorkflowEngineError("STARTER_FORBIDDEN", "该流程的发起范围配置不合法")


async def resolve_assignee(
    db: AsyncSession,
    spec: dict[str, Any] | None,
    instance: WorkflowInstanceModel,
) -> tuple[int, str] | None:
    if not spec:
        return None
    kind = spec.get("kind")
    if kind == "user":
        user = await _active_user(db, spec.get("user_id"))
        return (user.id, user.name) if user else None
    if kind == "initiator":
        user = await _active_user(db, instance.created_id)
        return (user.id, user.name) if user else None
    if kind == "dept_leader":
        initiator = await _active_user(db, instance.created_id)
        if initiator is None or initiator.dept_id is None:
            return None
        level = int(spec.get("level") or 1)
        dept_id: int | None = initiator.dept_id
        for _ in range(max(1, min(level, 3))):
            if dept_id is None:
                return None
            dept = await db.get(DeptModel, dept_id)
            if dept is None or dept.is_deleted or dept.status != 0:
                return None
            leader = await _active_user(db, dept.leader_id)
            if leader is not None:
                return (leader.id, leader.name)
            dept_id = dept.parent_id
        return None
    return None


def _approval_step_index(definition: WorkflowDefinition, node_id: str) -> int:
    approvals = [node.id for node in definition.nodes if node.type == "approval"]
    try:
        return approvals.index(node_id)
    except ValueError:
        return 0


def _due_at(definition: WorkflowDefinition, node_hours: int | None) -> datetime | None:
    hours = node_hours or definition.settings.sla_hours
    return _now() + timedelta(hours=hours) if hours else None


async def _ensure_task(
    db: AsyncSession,
    instance: WorkflowInstanceModel,
    definition: WorkflowDefinition,
    node_id: str,
    node_name: str,
    assignee: tuple[int, str],
    due_at: datetime | None,
) -> WorkflowTaskModel | None:
    existing = await db.scalar(
        select(WorkflowTaskModel).where(
            WorkflowTaskModel.instance_id == instance.id,
            WorkflowTaskModel.node_id == node_id,
            WorkflowTaskModel.status == "pending",
        )
    )
    if existing is not None:
        return None
    max_attempt = await db.scalar(
        select(func.coalesce(func.max(WorkflowTaskModel.attempt), 0)).where(
            WorkflowTaskModel.instance_id == instance.id,
            WorkflowTaskModel.node_id == node_id,
        )
    )
    task = WorkflowTaskModel(
        instance_id=instance.id,
        node_id=node_id,
        node_name=node_name[:64],
        attempt=int(max_attempt or 0) + 1,
        status="pending",
        assignee_id=assignee[0],
        assignee_name=(assignee[1] or "")[:32] or None,
        task_kind="approval",
        due_at=due_at,
        created_id=instance.created_id,
        updated_id=instance.created_id,
        step_index=_approval_step_index(definition, node_id),
        step_name=node_name[:64],
    )
    db.add(task)
    await db.flush()
    return task


async def _cancel_pending_tasks(
    db: AsyncSession, instance: WorkflowInstanceModel, reason: str
) -> None:
    pending = (
        await db.scalars(
            select(WorkflowTaskModel).where(
                WorkflowTaskModel.instance_id == instance.id,
                WorkflowTaskModel.status == "pending",
            )
        )
    ).all()
    now = _now()
    for task in pending:
        task.status = "cancelled"
        task.acted_at = now
        await append_event(
            db,
            instance.id,
            "task_cancelled",
            node_id=task.node_id,
            task_id=task.id,
            payload={"reason": reason, "node_name": task.node_name},
        )


async def _fail(
    db: AsyncSession,
    instance: WorkflowInstanceModel,
    node_id: str | None,
    code: str,
    message: str,
) -> None:
    instance.status = "failed"
    instance.error_code = code
    instance.error_message = message[:2000]
    instance.failed_node_id = node_id
    instance.current_node_id = node_id or instance.current_node_id
    instance.state_version = (instance.state_version or 0) + 1
    await append_event(
        db,
        instance.id,
        "instance_failed",
        node_id=node_id,
        payload={"error_code": code, "error_message": message[:2000]},
    )
    logger.warning(f"流程实例失败: instance={instance.id} node={node_id} code={code} {message}")
    await db.flush()


async def advance(
    db: AsyncSession, instance: WorkflowInstanceModel, definition: WorkflowDefinition
) -> None:
    """推进到下一个阻塞点（approval）或终点；幂等，可重入。"""
    if instance.status != "running":
        return
    approvals = [node for node in definition.nodes if node.type == "approval"]
    skipped = 0
    guard_failure: str | None = None
    node = definition.node(instance.current_node_id)
    if node is None:
        start = next((item for item in definition.nodes if item.type == "start"), None)
        if start is None:
            await _fail(db, instance, None, "DEF_START", "流程缺少开始节点")
            return
        node = start
        instance.current_node_id = node.id

    for _ in range(300):
        if node.type == "start":
            edge = definition.edge(node.id, "always")
            if edge is None:
                await _fail(db, instance, node.id, "DEF_START_EDGE", "开始节点缺少出边")
                return
            node = definition.node(edge.to)
            if node is None:
                await _fail(db, instance, None, "DEF_EDGE_REF", "流程连线指向不存在的节点")
                return
            instance.current_node_id = node.id
            continue

        if node.type == "gate":
            try:
                passed = eval_condition(node.when, instance.data or {}, definition)
            except ConditionEvalError as exc:
                await _fail(db, instance, node.id, "GUARD_EVAL_ERROR", str(exc))
                return
            edge = definition.edge(node.id, "pass" if passed else "fail")
            if edge is None:
                await _fail(db, instance, node.id, "DEF_APPROVAL_EDGES", "gate 节点缺少出口")
                return
            if not passed:
                guard_failure = f"条件不满足：{node.name}"
            node = definition.node(edge.to)
            if node is None:
                await _fail(db, instance, None, "DEF_EDGE_REF", "流程连线指向不存在的节点")
                return
            instance.current_node_id = node.id
            continue

        if node.type == "approval":
            try:
                applies = eval_condition(node.when, instance.data or {}, definition)
            except ConditionEvalError as exc:
                await _fail(db, instance, node.id, "GUARD_EVAL_ERROR", str(exc))
                return
            if not applies:
                skipped += 1
                await append_event(
                    db,
                    instance.id,
                    "node_skipped",
                    node_id=node.id,
                    payload={"node_name": node.name, "reason": "when=false"},
                )
                edge = definition.edge(node.id, "approve")
                if edge is None:
                    await _fail(db, instance, node.id, "DEF_APPROVAL_EDGES", "审批节点缺少 approve 出边")
                    return
                node = definition.node(edge.to)
                if node is None:
                    await _fail(db, instance, None, "DEF_EDGE_REF", "流程连线指向不存在的节点")
                    return
                instance.current_node_id = node.id
                continue

            assignee = await resolve_assignee(db, node.assignee.model_dump() if node.assignee else None, instance)
            if assignee is None:
                await _fail(
                    db,
                    instance,
                    node.id,
                    "NO_ASSIGNEE",
                    f"「{node.name}」无法解析审批人，请检查审批人配置或部门负责人",
                )
                return
            task = await _ensure_task(
                db,
                instance,
                definition,
                node.id,
                node.name,
                assignee,
                _due_at(definition, node.due_hours),
            )
            instance.current_node_id = node.id
            instance.state_version = (instance.state_version or 0) + 1
            if task is not None:
                await append_event(
                    db,
                    instance.id,
                    "task_created",
                    node_id=node.id,
                    task_id=task.id,
                    payload={
                        "node_name": node.name,
                        "assignee_id": assignee[0],
                        "assignee_name": assignee[1],
                        "attempt": task.attempt,
                        "due_at": task.due_at.isoformat() if task.due_at else None,
                    },
                )
            await db.flush()
            return

        if node.type == "end":
            await _cancel_pending_tasks(db, instance, "instance ended")
            instance.current_node_id = node.id
            instance.ended_at = _now()
            instance.state_version = (instance.state_version or 0) + 1
            if guard_failure is None and skipped and skipped == len(approvals):
                if definition.settings.skip_policy == "reject" or definition.settings.skip_policy is None:
                    instance.status = "rejected"
                    instance.result = "rejected"
                    instance.error_code = "SKIPPED_BY_GUARD"
                    instance.error_message = "所有审批节点均不满足适用条件"
                    await append_event(
                        db,
                        instance.id,
                        "instance_rejected",
                        payload={"reason": "SKIPPED_BY_GUARD", "node_name": node.name},
                    )
                else:
                    instance.status = "completed"
                    instance.result = "approved"
                    instance.error_code = None
                    instance.error_message = None
                    await append_event(
                        db,
                        instance.id,
                        "instance_auto_approved",
                        payload={"reason": "ALL_NODES_SKIPPED", "node_name": node.name},
                    )
            elif node.outcome == "approved":
                instance.status = "completed"
                instance.result = "approved"
                instance.error_code = None
                instance.error_message = None
                await append_event(
                    db,
                    instance.id,
                    "instance_completed",
                    payload={"node_name": node.name},
                )
            else:
                instance.status = "rejected"
                instance.result = "rejected"
                instance.error_code = "GUARD_REJECTED" if guard_failure else "TASK_REJECTED"
                instance.error_message = guard_failure or instance.error_message
                await append_event(
                    db,
                    instance.id,
                    "instance_rejected",
                    payload={"node_name": node.name, "reason": instance.error_message},
                )
            await db.flush()
            return

        await _fail(db, instance, node.id, "DEF_NODE_TYPE", f"不支持的节点类型: {node.type}")
        return

    await _fail(db, instance, instance.current_node_id, "ADVANCE_LOOP", "流程推进超过安全步数")


async def start_instance(
    db: AsyncSession,
    workflow: WorkflowModel,
    version: WorkflowVersionModel,
    definition: WorkflowDefinition,
    data: dict[str, Any],
    actor: Actor,
    request_id: str | None,
) -> WorkflowInstanceModel:
    await assert_starter_allowed(db, workflow, actor)
    if request_id:
        existing = await db.scalar(
            select(WorkflowInstanceModel).where(
                WorkflowInstanceModel.workflow_id == workflow.id,
                WorkflowInstanceModel.created_id == actor.id,
                WorkflowInstanceModel.request_id == request_id,
                WorkflowInstanceModel.is_deleted.is_(False),
            )
        )
        if existing is not None:
            return existing

    start = next((node for node in definition.nodes if node.type == "start"), None)
    if start is None:
        raise WorkflowEngineError("DEF_START", "流程缺少开始节点")
    now = _now()
    due_at = None
    if definition.settings.sla_hours:
        due_at = now + timedelta(hours=definition.settings.sla_hours)
    instance = WorkflowInstanceModel(
        workflow_id=workflow.id,
        workflow_name=workflow.name,
        version_id=version.id,
        version=version.version,
        status="running",
        result=None,
        current_node_id=start.id,
        data=data,
        request_id=request_id,
        started_at=now,
        due_at=due_at,
        state_version=0,
        created_id=actor.id,
        updated_id=actor.id,
        # 旧列兼容
        current_index=0,
        steps=[],
        context=data,
        error=None,
    )
    db.add(instance)
    await db.flush()
    await append_event(
        db,
        instance.id,
        "instance_started",
        actor=actor,
        payload={"workflow_name": workflow.name, "version": version.version, "request_id": request_id},
    )
    await advance(db, instance, definition)
    await db.flush()
    return instance


async def _load_task(db: AsyncSession, task_id: int) -> WorkflowTaskModel:
    task = await db.get(WorkflowTaskModel, task_id)
    if task is None or task.is_deleted:
        raise WorkflowEngineError("TASK_NOT_FOUND", "审批任务不存在")
    return task


def _check_actor(task: WorkflowTaskModel, actor: Actor) -> None:
    if actor.is_superuser:
        return
    if task.assignee_id != actor.id:
        raise WorkflowEngineError("TASK_FORBIDDEN", "你不是该任务的当前处理人")


async def _cas_task(
    db: AsyncSession,
    task_id: int,
    *,
    actor: Actor,
    status: str,
    comment: str | None,
) -> WorkflowTaskModel:
    result = await db.execute(
        update(WorkflowTaskModel)
        .where(WorkflowTaskModel.id == task_id, WorkflowTaskModel.status == "pending")
        .values(
            status=status,
            actor_id=actor.id,
            comment=comment,
            acted_at=_now(),
            updated_id=actor.id,
        )
    )
    if result.rowcount == 0:
        raise WorkflowEngineError("TASK_NOT_PENDING", "任务已处理或已失效")
    task = await _load_task(db, task_id)
    await db.refresh(task)
    return task


async def approve_task(
    db: AsyncSession, task_id: int, actor: Actor, comment: str | None
) -> WorkflowInstanceModel:
    task = await _load_task(db, task_id)
    _check_actor(task, actor)
    task = await _cas_task(db, task_id, actor=actor, status="approved", comment=comment)
    instance = await lock_instance(db, task.instance_id)
    if instance.status != "running":
        raise WorkflowEngineError("INSTANCE_FINAL", "实例已结束，无法审批")
    definition = await load_definition(db, instance.version_id)
    node = definition.node(task.node_id)
    if node is None:
        raise WorkflowEngineError("NODE_NOT_FOUND", "任务对应的节点不存在")
    await append_event(
        db,
        instance.id,
        "task_approved",
        node_id=node.id,
        task_id=task.id,
        actor=actor,
        payload={"node_name": node.name, "comment": comment},
    )
    edge = definition.edge(node.id, "approve")
    if edge is None:
        raise WorkflowEngineError("DEF_APPROVAL_EDGES", "审批节点缺少 approve 出边")
    instance.current_node_id = edge.to
    instance.state_version = (instance.state_version or 0) + 1
    await advance(db, instance, definition)
    await db.flush()
    return instance


async def reject_task(
    db: AsyncSession, task_id: int, actor: Actor, comment: str
) -> WorkflowInstanceModel:
    if not comment or not comment.strip():
        raise WorkflowEngineError("COMMENT_REQUIRED", "拒绝必须填写意见")
    task = await _load_task(db, task_id)
    _check_actor(task, actor)
    task = await _cas_task(db, task_id, actor=actor, status="rejected", comment=comment)
    instance = await lock_instance(db, task.instance_id)
    if instance.status != "running":
        raise WorkflowEngineError("INSTANCE_FINAL", "实例已结束，无法审批")
    definition = await load_definition(db, instance.version_id)
    node = definition.node(task.node_id)
    if node is None:
        raise WorkflowEngineError("NODE_NOT_FOUND", "任务对应的节点不存在")
    await append_event(
        db,
        instance.id,
        "task_rejected",
        node_id=node.id,
        task_id=task.id,
        actor=actor,
        payload={"node_name": node.name, "comment": comment},
    )
    edge = definition.edge(node.id, "reject")
    if edge is None:
        raise WorkflowEngineError("DEF_APPROVAL_EDGES", "审批节点缺少 reject 出边")
    instance.current_node_id = edge.to
    instance.error_message = comment
    instance.state_version = (instance.state_version or 0) + 1
    await advance(db, instance, definition)
    await db.flush()
    return instance


async def transfer_task(
    db: AsyncSession,
    task_id: int,
    actor: Actor,
    target_user_id: int,
    reason: str | None,
) -> WorkflowTaskModel:
    task = await _load_task(db, task_id)
    _check_actor(task, actor)
    instance = await lock_instance(db, task.instance_id)
    if instance.status != "running":
        raise WorkflowEngineError("INSTANCE_FINAL", "实例已结束，无法转交")
    definition = await load_definition(db, instance.version_id)
    node = definition.node(task.node_id)
    if node is None or node.type != "approval":
        raise WorkflowEngineError("NODE_NOT_FOUND", "任务对应的审批节点不存在")
    if node.policy is None or not node.policy.allow_transfer:
        raise WorkflowEngineError("TRANSFER_FORBIDDEN", "该节点不允许转交")
    if target_user_id == task.assignee_id:
        raise WorkflowEngineError("TRANSFER_TARGET_INVALID", "不能转交给自己")
    target = await _active_user(db, target_user_id)
    if target is None:
        raise WorkflowEngineError("TRANSFER_TARGET_INVALID", "转交目标不存在或已停用")

    result = await db.execute(
        update(WorkflowTaskModel)
        .where(WorkflowTaskModel.id == task_id, WorkflowTaskModel.status == "pending")
        .values(status="transferred", actor_id=actor.id, acted_at=_now(), updated_id=actor.id)
    )
    if result.rowcount == 0:
        raise WorkflowEngineError("TASK_NOT_PENDING", "任务已处理或已失效")
    await db.refresh(task)

    max_attempt = await db.scalar(
        select(func.coalesce(func.max(WorkflowTaskModel.attempt), 0)).where(
            WorkflowTaskModel.instance_id == instance.id,
            WorkflowTaskModel.node_id == task.node_id,
        )
    )
    new_task = WorkflowTaskModel(
        instance_id=instance.id,
        node_id=task.node_id,
        node_name=task.node_name,
        attempt=int(max_attempt or 0) + 1,
        status="pending",
        assignee_id=target.id,
        assignee_name=(target.name or "")[:32] or None,
        task_kind="approval",
        due_at=task.due_at,
        transfer_from_id=task.id,
        created_id=actor.id,
        updated_id=actor.id,
        step_index=task.step_index,
        step_name=task.step_name,
    )
    db.add(new_task)
    await db.flush()
    await append_event(
        db,
        instance.id,
        "task_transferred",
        node_id=task.node_id,
        task_id=task.id,
        actor=actor,
        payload={
            "node_name": task.node_name,
            "from_user_id": task.assignee_id,
            "to_user_id": target.id,
            "to_user_name": target.name,
            "reason": reason,
        },
    )
    return new_task


async def withdraw_instance(
    db: AsyncSession, instance_id: int, actor: Actor
) -> WorkflowInstanceModel:
    instance = await lock_instance(db, instance_id)
    if instance.created_id != actor.id and not actor.is_superuser:
        raise WorkflowEngineError("WITHDRAW_FORBIDDEN", "只有发起人可以撤回")
    if instance.status != "running":
        raise WorkflowEngineError("INSTANCE_FINAL", "实例已结束，无法撤回")
    definition = await load_definition(db, instance.version_id)
    if not definition.settings.withdraw.enabled:
        raise WorkflowEngineError("WITHDRAW_NOT_ALLOWED", "该流程不允许撤回")
    window = definition.settings.withdraw.window_minutes or 0
    if window and instance.created_time:
        created = instance.created_time
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)
        if _now() > created + timedelta(minutes=window):
            raise WorkflowEngineError("WITHDRAW_NOT_ALLOWED", "已超过撤回时间窗口")
    acted = await db.scalar(
        select(func.count())
        .select_from(WorkflowTaskModel)
        .where(
            WorkflowTaskModel.instance_id == instance.id,
            WorkflowTaskModel.status.in_(["approved", "rejected", "transferred"]),
        )
    )
    if acted:
        raise WorkflowEngineError("WITHDRAW_NOT_ALLOWED", "已有审批动作，不能撤回")
    await _cancel_pending_tasks(db, instance, "withdrawn")
    instance.status = "cancelled"
    instance.result = "withdrawn"
    instance.ended_at = _now()
    instance.state_version = (instance.state_version or 0) + 1
    await append_event(db, instance.id, "instance_withdrawn", actor=actor)
    await db.flush()
    return instance


async def cancel_instance(
    db: AsyncSession, instance_id: int, actor: Actor, reason: str
) -> WorkflowInstanceModel:
    if not reason or not reason.strip():
        raise WorkflowEngineError("REASON_REQUIRED", "终止实例必须填写原因")
    instance = await lock_instance(db, instance_id)
    if instance.status not in {"running", "failed"}:
        raise WorkflowEngineError("INSTANCE_FINAL", "实例已结束，无法终止")
    await _cancel_pending_tasks(db, instance, reason)
    instance.status = "cancelled"
    instance.result = "cancelled"
    instance.error_code = None
    instance.error_message = reason[:2000]
    instance.ended_at = _now()
    instance.state_version = (instance.state_version or 0) + 1
    await append_event(
        db,
        instance.id,
        "instance_cancelled",
        actor=actor,
        payload={"reason": reason},
    )
    await db.flush()
    return instance


async def retry_instance(
    db: AsyncSession, instance_id: int, actor: Actor, reason: str
) -> WorkflowInstanceModel:
    if not reason or not reason.strip():
        raise WorkflowEngineError("REASON_REQUIRED", "重试实例必须填写原因")
    instance = await lock_instance(db, instance_id)
    if instance.status != "failed":
        raise WorkflowEngineError("NOT_FAILED", "只有失败实例可以重试")
    definition = await load_definition(db, instance.version_id)
    if not instance.failed_node_id:
        raise WorkflowEngineError("NODE_NOT_FOUND", "失败实例缺少失败节点")
    await append_event(
        db,
        instance.id,
        "instance_retried",
        node_id=instance.failed_node_id,
        actor=actor,
        payload={"reason": reason},
    )
    instance.status = "running"
    instance.error_code = None
    instance.error_message = None
    instance.current_node_id = instance.failed_node_id
    instance.failed_node_id = None
    instance.ended_at = None
    instance.state_version = (instance.state_version or 0) + 1
    await advance(db, instance, definition)
    await db.flush()
    return instance
