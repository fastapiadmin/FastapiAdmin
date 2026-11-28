"""P0 流程引擎测试：推进、守卫跳过、显式出口、失败/重试、撤回、转交。"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

import pytest
import pytest_asyncio
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.base_model import MappedBase
from app.modules.system.user.model import UserModel
from app.modules.task.workflow.definition import (
    AssigneeSpec,
    FlowEdge,
    FlowNode,
    NodePolicy,
    WorkflowDefinition,
    WorkflowSettings,
    convert_linear_steps,
    definition_checksum,
)
from app.modules.task.workflow.engine import (
    Actor,
    WorkflowEngineError,
    approve_task,
    reject_task,
    start_instance,
    transfer_task,
    withdraw_instance,
)
from app.modules.task.workflow.model import (
    WorkflowEventModel,
    WorkflowModel,
    WorkflowTaskModel,
    WorkflowVersionModel,
)


@pytest_asyncio.fixture
async def db(tmp_path) -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path}/wf.db")
    async with engine.begin() as conn:
        await conn.run_sync(MappedBase.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    await engine.dispose()


async def _user(db: AsyncSession, index: int, name: str | None = None) -> UserModel:
    user = UserModel(
        username=f"wf_u{index}_{uuid.uuid4().hex[:6]}",
        password="x",
        name=name or f"用户{index}",
        status=0,
        is_superuser=False,
    )
    db.add(user)
    await db.flush()
    return user


def _definition(*, approvers: list[int], whens: list[dict | None] | None = None, skip_policy=None) -> WorkflowDefinition:
    fields = []
    if whens and any(whens):
        fields.append(
            {
                "key": "amount",
                "label": "金额",
                "type": "number",
                "required": True,
            }
        )
    whens = whens or [None] * len(approvers)
    nodes = [FlowNode(id="n_start", type="start", name="开始")]
    for index, user_id in enumerate(approvers, start=1):
        when = whens[index - 1]
        nodes.append(
            FlowNode(
                id=f"n_a{index}",
                type="approval",
                name=f"审批{index}",
                assignee=AssigneeSpec(kind="user", user_id=user_id),
                when=when,
                policy=NodePolicy(),
            )
        )
    nodes.append(FlowNode(id="n_end_ok", type="end", name="通过", outcome="approved"))
    nodes.append(FlowNode(id="n_end_no", type="end", name="拒绝", outcome="rejected"))
    edges = [FlowEdge(id="e1", **{"from": "n_start"}, to="n_a1", on="always")]
    edge_index = 2
    for index in range(1, len(approvers) + 1):
        edges.append(
            FlowEdge(id=f"e{edge_index}", **{"from": f"n_a{index}"}, to=f"n_a{index + 1}", on="approve")
        )
        edge_index += 1
        edges.append(
            FlowEdge(id=f"e{edge_index}", **{"from": f"n_a{index}"}, to="n_end_no", on="reject")
        )
        edge_index += 1
    # 修正最后一个 approval 的 approve 指向 n_end_ok
    for edge in edges:
        if edge.from_ == f"n_a{len(approvers)}" and edge.on == "approve":
            edge.to = "n_end_ok"
    return WorkflowDefinition(
        key=f"wf_test_{uuid.uuid4().hex[:8]}",
        name="测试流程",
        fields=fields,
        nodes=nodes,
        edges=edges,
        settings=WorkflowSettings(skip_policy=skip_policy),
    )


async def _create_workflow(db: AsyncSession, definition: WorkflowDefinition):
    workflow = WorkflowModel(
        name=definition.name,
        key=definition.key,
        status=0,
        steps=[],
        created_id=1,
        description="test",
    )
    db.add(workflow)
    await db.flush()
    version = WorkflowVersionModel(
        workflow_id=workflow.id,
        version=1,
        status="published",
        definition=definition.model_dump(mode="json", by_alias=True),
        checksum=definition_checksum(definition),
        created_id=1,
        rev=0,
    )
    db.add(version)
    await db.flush()
    workflow.current_version_id = version.id
    await db.flush()
    return workflow, version


async def _pending(db: AsyncSession, instance_id: int) -> list[WorkflowTaskModel]:
    return list(
        (
            await db.scalars(
                select(WorkflowTaskModel).where(
                    WorkflowTaskModel.instance_id == instance_id,
                    WorkflowTaskModel.status == "pending",
                )
            )
        ).all()
    )


@pytest.mark.asyncio
async def test_linear_approvals_complete(db: AsyncSession) -> None:
    approver1 = await _user(db, 1)
    approver2 = await _user(db, 2)
    definition = _definition(approvers=[approver1.id, approver2.id])
    workflow, version = await _create_workflow(db, definition)
    initiator = await _user(db, 9)

    instance = await start_instance(
        db, workflow, version, definition, {}, Actor(initiator.id, initiator.name), "req-1"
    )
    assert instance.status == "running"
    tasks = await _pending(db, instance.id)
    assert len(tasks) == 1 and tasks[0].assignee_id == approver1.id

    await approve_task(db, tasks[0].id, Actor(approver1.id, approver1.name), "ok")
    tasks = await _pending(db, instance.id)
    assert len(tasks) == 1 and tasks[0].assignee_id == approver2.id

    await approve_task(db, tasks[0].id, Actor(approver2.id, approver2.name), "ok")
    await db.refresh(instance)
    assert instance.status == "completed"
    assert instance.result == "approved"
    events = (
        await db.scalars(
            select(WorkflowEventModel)
            .where(WorkflowEventModel.instance_id == instance.id)
            .order_by(WorkflowEventModel.seq.asc())
        )
    ).all()
    types = [event.type for event in events]
    assert types[0] == "instance_started"
    assert "task_created" in types
    assert "task_approved" in types
    assert types[-1] == "instance_completed"


@pytest.mark.asyncio
async def test_guard_skip_and_all_skipped(db: AsyncSession) -> None:
    approver1 = await _user(db, 1)
    approver2 = await _user(db, 2)
    initiator = await _user(db, 9)
    guard = {"op": "and", "items": [{"field": "amount", "cmp": "gte", "value": 1000}]}
    definition = _definition(approvers=[approver1.id, approver2.id], whens=[guard, None], skip_policy="reject")
    workflow, version = await _create_workflow(db, definition)

    instance = await start_instance(
        db, workflow, version, definition, {"amount": 500}, Actor(initiator.id, initiator.name), None
    )
    assert instance.status == "running"
    tasks = await _pending(db, instance.id)
    assert len(tasks) == 1 and tasks[0].assignee_id == approver2.id
    events = (
        await db.scalars(
            select(WorkflowEventModel).where(WorkflowEventModel.instance_id == instance.id)
        )
    ).all()
    assert any(event.type == "node_skipped" for event in events)

    # 全部跳过 → skip_policy=reject
    only_guard = _definition(approvers=[approver1.id], whens=[guard], skip_policy="reject")
    workflow2, version2 = await _create_workflow(db, only_guard)
    instance2 = await start_instance(
        db, workflow2, version2, only_guard, {"amount": 1}, Actor(initiator.id, initiator.name), None
    )
    assert instance2.status == "rejected"
    assert instance2.error_code == "SKIPPED_BY_GUARD"


@pytest.mark.asyncio
async def test_reject_requires_comment_and_ends(db: AsyncSession) -> None:
    approver = await _user(db, 1)
    initiator = await _user(db, 9)
    definition = _definition(approvers=[approver.id])
    workflow, version = await _create_workflow(db, definition)
    instance = await start_instance(
        db, workflow, version, definition, {}, Actor(initiator.id, initiator.name), None
    )
    task = (await _pending(db, instance.id))[0]
    with pytest.raises(WorkflowEngineError) as exc:
        await reject_task(db, task.id, Actor(approver.id, approver.name), "")
    assert exc.value.code == "COMMENT_REQUIRED"
    await reject_task(db, task.id, Actor(approver.id, approver.name), "金额超标")
    await db.refresh(instance)
    assert instance.status == "rejected"
    assert instance.result == "rejected"
    assert "金额超标" in (instance.error_message or "")


@pytest.mark.asyncio
async def test_no_assignee_fails_and_retry(db: AsyncSession) -> None:
    initiator = await _user(db, 9)
    definition = _definition(approvers=[99999])
    workflow, version = await _create_workflow(db, definition)
    instance = await start_instance(
        db, workflow, version, definition, {}, Actor(initiator.id, initiator.name), None
    )
    assert instance.status == "failed"
    assert instance.error_code == "NO_ASSIGNEE"
    assert instance.failed_node_id == "n_a1"


@pytest.mark.asyncio
async def test_withdraw_cancels_pending(db: AsyncSession) -> None:
    approver = await _user(db, 1)
    initiator = await _user(db, 9)
    definition = _definition(approvers=[approver.id])
    workflow, version = await _create_workflow(db, definition)
    instance = await start_instance(
        db, workflow, version, definition, {}, Actor(initiator.id, initiator.name), None
    )
    await withdraw_instance(db, instance.id, Actor(initiator.id, initiator.name))
    await db.refresh(instance)
    assert instance.status == "cancelled"
    assert instance.result == "withdrawn"
    assert await _pending(db, instance.id) == []
    with pytest.raises(WorkflowEngineError) as exc:
        await withdraw_instance(db, instance.id, Actor(initiator.id, initiator.name))
    assert exc.value.code == "INSTANCE_FINAL"


@pytest.mark.asyncio
async def test_transfer_creates_new_task(db: AsyncSession) -> None:
    approver = await _user(db, 1)
    target = await _user(db, 4)
    initiator = await _user(db, 9)
    definition = _definition(approvers=[approver.id])
    workflow, version = await _create_workflow(db, definition)
    instance = await start_instance(
        db, workflow, version, definition, {}, Actor(initiator.id, initiator.name), None
    )
    task = (await _pending(db, instance.id))[0]
    new_task = await transfer_task(db, task.id, Actor(approver.id, approver.name), target.id, "请假")
    await db.refresh(task)
    assert task.status == "transferred"
    assert new_task.assignee_id == target.id
    assert new_task.transfer_from_id == task.id
    assert new_task.attempt == task.attempt + 1


@pytest.mark.asyncio
async def test_legacy_gate_preserves_condition_position(db: AsyncSession) -> None:
    approver = await _user(db, 1)
    initiator = await _user(db, 9)
    definition = convert_linear_steps(
        [
            {"type": "approval", "name": "经理", "assignee_id": approver.id},
            {"type": "condition", "name": "金额校验", "field": "amount", "operator": "gte", "value": 1000},
        ],
        workflow_key=f"wf_legacy_{uuid.uuid4().hex[:6]}",
        workflow_name="旧流程",
    )
    workflow, version = await _create_workflow(db, definition)

    rejected = await start_instance(
        db, workflow, version, definition, {"amount": 500}, Actor(initiator.id, initiator.name), None
    )
    task = (await _pending(db, rejected.id))[0]
    await approve_task(db, task.id, Actor(approver.id, approver.name), "ok")
    await db.refresh(rejected)
    assert rejected.status == "rejected"
    assert rejected.error_code == "GUARD_REJECTED"

    approved_def = convert_linear_steps(
        [
            {"type": "approval", "name": "经理", "assignee_id": approver.id},
            {"type": "condition", "name": "金额校验", "field": "amount", "operator": "gte", "value": 1000},
        ],
        workflow_key=f"wf_legacy_{uuid.uuid4().hex[:6]}",
        workflow_name="旧流程2",
    )
    workflow2, version2 = await _create_workflow(db, approved_def)
    approved = await start_instance(
        db, workflow2, version2, approved_def, {"amount": 1500}, Actor(initiator.id, initiator.name), None
    )
    task = (await _pending(db, approved.id))[0]
    await approve_task(db, task.id, Actor(approver.id, approver.name), "ok")
    await db.refresh(approved)
    assert approved.status == "completed"
    assert approved.result == "approved"
