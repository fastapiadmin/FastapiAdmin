"""AI HITL → 系统工单桥接：工单标记、创建/关闭与确认入口测试。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import event, select

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.database import async_db_session
from app.core.logger import logger
from app.modules.system.ticket.model import TicketModel
from app.modules.system.ticket.schema import TicketCreateSchema
from app.modules.system.ticket.service import TicketService
from app.modules.system.user.model import UserModel
from app.modules.task.ai.chat.approval_model import AiToolApprovalModel
from app.modules.task.ai.chat.hitl_ticket import (
    close_hitl_ticket,
    create_hitl_ticket,
    find_hitl_ticket,
    hitl_ticket_mark,
    parse_hitl_ticket_mark,
)

CHAT_PREFIX = "/task/ai/chat"


def test_hitl_ticket_mark_roundtrip() -> None:
    assert hitl_ticket_mark("tool", "run-1") == "ai-hitl:tool:run-1"
    assert parse_hitl_ticket_mark("ai-hitl:tool:run-1") == ("tool", "run-1")
    assert parse_hitl_ticket_mark("ai-hitl:workflow:run-2") == ("workflow", "run-2")
    assert parse_hitl_ticket_mark("普通工单描述") is None
    assert parse_hitl_ticket_mark(None) is None
    assert parse_hitl_ticket_mark("ai-hitl:") is None


async def _admin_auth() -> AuthSchema:
    async with async_db_session() as db:
        admin = (await db.execute(select(UserModel).where(UserModel.username == "admin"))).scalar_one()
        return AuthSchema(user=CoreUserSchema.model_validate(admin))


async def test_create_find_and_close_hitl_ticket(test_client) -> None:
    auth = await _admin_auth()
    run_id = f"tool-{uuid.uuid4().hex}"
    async with async_db_session() as db, db.begin():
        ticket_id = await create_hitl_ticket(
            auth,
            db,
            kind="tool",
            run_id=run_id,
            title="【AI 待确认】create_ticket",
            summary="AI 写操作待确认：create_ticket",
            content="来源：AI 智能助手（Agno 待确认）",
        )
        assert ticket_id
        found = await find_hitl_ticket(auth, db, kind="tool", run_id=run_id)
        assert found == ticket_id
        await close_hitl_ticket(auth, db, ticket_id, approved=False, reply="用户已拒绝该 AI 操作")

    async with async_db_session() as db:
        ticket = await db.get(TicketModel, ticket_id)
        assert ticket is not None
        assert ticket.description == hitl_ticket_mark("tool", run_id)
        assert ticket.status == 3
        assert ticket.reply == "用户已拒绝该 AI 操作"


async def test_find_hitl_ticket_returns_latest_for_duplicate_mark(test_client) -> None:
    """同一 run_id 多次暂停会留下多张工单，关闭时必须指向最新一张。"""
    auth = await _admin_auth()
    run_id = f"workflow-{uuid.uuid4().hex}"
    first = await _make_ticket(hitl_ticket_mark("workflow", run_id))
    second = await _make_ticket(hitl_ticket_mark("workflow", run_id))
    assert first != second
    async with async_db_session() as db:
        assert await find_hitl_ticket(auth, db, kind="workflow", run_id=run_id) == second


async def _make_pending_tool_ticket(session_id: str = "hitl-session") -> tuple[int, str]:
    """建一条待确认写工具行 + 对应工单，返回 (工单ID, run_id)。"""
    auth = await _admin_auth()
    run_id = f"run-{uuid.uuid4().hex}"
    async with async_db_session() as db, db.begin():
        row = AiToolApprovalModel(
            user_id=auth.user.id,
            agno_run_id=run_id,
            session_id=session_id,
            tool_name="create_ticket",
            arguments={"title": "工单"},
            requirements=[],
            summary="Agno 待确认：create_ticket",
            status="pending",
            expires_at=datetime.now(UTC) + timedelta(seconds=300),
        )
        db.add(row)
        await db.flush()
        ticket_id = await create_hitl_ticket(
            auth,
            db,
            kind="tool",
            run_id=run_id,
            title="【AI 待确认】create_ticket",
            summary="AI 写操作待确认：create_ticket",
            content="来源：AI 智能助手（Agno 待确认）",
        )
        assert ticket_id
        row.ticket_id = ticket_id
    return ticket_id, run_id


async def _make_ticket(description: str | None = None) -> int:
    auth = await _admin_auth()
    async with async_db_session() as db, db.begin():
        ticket = await TicketService(auth, db).create(
            TicketCreateSchema(
                title="AI 桥接测试工单",
                ticket_content="test",
                summary="test",
                ticket_type="other",
                description=description,
            )
        )
        return int(ticket.id)


async def test_decide_tool_ticket_reject(test_client, auth_headers) -> None:
    ticket_id, run_id = await _make_pending_tool_ticket()
    resp = test_client.post(
        f"{CHAT_PREFIX}/hitl/tickets/{ticket_id}/decision",
        json={"approved": False},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["data"]["status"] == "rejected"

    async with async_db_session() as db:
        row = (await db.execute(select(AiToolApprovalModel).where(AiToolApprovalModel.agno_run_id == run_id))).scalar_one()
        assert row.status == "rejected"
        assert row.resolved_at is not None
        ticket = await db.get(TicketModel, ticket_id)
        assert ticket is not None
        assert ticket.status == 3
        assert "拒绝" in (ticket.reply or "")


@pytest.mark.parametrize("fail_close", [False, True])
async def test_revoked_tool_rejection_survives_ticket_flush_failure(test_client, monkeypatch, fail_close) -> None:
    from app.modules.task.ai.tools import write_tools

    auth = await _admin_auth()
    ticket_id, run_id = await _make_pending_tool_ticket()

    async def revoked(*args):
        raise PermissionError("revoked")

    def violate_ticket_constraint(mapper, connection, target):
        if target.id == ticket_id:
            target.status = None  # 真实 UPDATE 触发 NOT NULL 约束，不能只模拟 service 抛错。
            target.reply = "e2e_private_reply"

    monkeypatch.setattr(write_tools, "current_tool_auth", revoked)
    warnings = []
    sink = logger.add(warnings.append, filter=lambda record: record["name"] == "app.modules.task.ai.chat.hitl_ticket", level="WARNING")
    if fail_close:
        event.listen(TicketModel, "before_update", violate_ticket_constraint)
    try:
        with pytest.raises(PermissionError, match="无执行权限"):
            await write_tools.confirm_tool(auth, None, run_id)
    finally:
        if fail_close:
            event.remove(TicketModel, "before_update", violate_ticket_constraint)
        logger.remove(sink)

    async with async_db_session() as db:
        row = (await db.execute(select(AiToolApprovalModel).where(AiToolApprovalModel.agno_run_id == run_id))).scalar_one()
        assert row.status == "rejected"
        assert row.resolved_at is not None
        ticket = await db.get(TicketModel, ticket_id)
        assert ticket is not None
        if fail_close:
            assert ticket.status == 0 and ticket.reply is None
            warning = "".join(warnings)
            assert f"ticket_id={ticket_id}" in warning and "IntegrityError" in warning
            assert "e2e_private_reply" not in warning and "UPDATE sys_ticket" not in warning
        else:
            assert ticket.status == 3 and "无执行权限" in ticket.reply
            assert not warnings

    with pytest.raises(ValueError, match="已处理"):
        await write_tools.confirm_tool(auth, None, run_id)


async def test_decide_non_hitl_ticket_returns_error(test_client, auth_headers) -> None:
    ticket_id = await _make_ticket("这不是 AI 待确认工单")
    resp = test_client.post(
        f"{CHAT_PREFIX}/hitl/tickets/{ticket_id}/decision",
        json={"approved": True},
        headers=auth_headers,
    )
    assert resp.status_code == 400, resp.text
    assert resp.json()["success"] is False
    assert "不是 AI 待确认工单" in resp.json()["msg"]


async def test_decide_unknown_hitl_kind_returns_error(test_client, auth_headers) -> None:
    ticket_id = await _make_ticket(hitl_ticket_mark("weird", "run-1"))
    resp = test_client.post(
        f"{CHAT_PREFIX}/hitl/tickets/{ticket_id}/decision",
        json={"approved": True},
        headers=auth_headers,
    )
    assert resp.status_code == 400, resp.text
    assert "未知的 AI 待确认类型" in resp.json()["msg"]


async def test_decide_workflow_missing_run_returns_error(test_client, auth_headers) -> None:
    ticket_id = await _make_ticket(hitl_ticket_mark("workflow", f"no-such-{uuid.uuid4().hex}"))
    resp = test_client.post(
        f"{CHAT_PREFIX}/hitl/tickets/{ticket_id}/decision",
        json={"approved": True},
        headers=auth_headers,
    )
    assert resp.status_code == 400, resp.text
    assert "不存在或已处理" in resp.json()["msg"]


async def test_workflow_hitl_decision_is_scoped_to_run_owner(test_client, monkeypatch) -> None:
    """普通用户不能凭描述标记处理别人暂停中的 AI Workflow。"""
    from app.modules.task.ai.chat.hitl_ticket import _decide_workflow
    from app.modules.task.ai.management.model import AiWorkflowRunModel
    from app.modules.task.ai.management.service import AiWorkflowService

    owner = await _admin_auth()
    run_id = f"workflow-{uuid.uuid4().hex}"
    async with async_db_session() as db, db.begin():
        db.add(
            AiWorkflowRunModel(
                workflow_id=1,
                workflow_code="ownership-test",
                workflow_name="归属校验测试",
                agno_run_id=run_id,
                requirements=[{"step_id": "step-1"}],
                session_id="session-1",
                status="paused",
                created_id=owner.user.id,
            )
        )

    called: list[dict] = []

    async def fake_resume(self, **kwargs):
        called.append(kwargs)
        return {"status": "paused"}

    monkeypatch.setattr(AiWorkflowService, "resume", fake_resume)
    other = AuthSchema(user=CoreUserSchema(id=987654321, username="other-user"))

    async with async_db_session() as db:
        with pytest.raises(ValueError, match="不存在或已处理"):
            await _decide_workflow(other, db, None, run_id, True)
    assert not called

    async with async_db_session() as db:
        assert await _decide_workflow(owner, db, None, run_id, True) == {"status": "paused"}
    assert called and called[0]["run_id"] == run_id


async def test_workflow_hitl_decision_uses_latest_paused_run(test_client, monkeypatch) -> None:
    """历史数据存在同 run_id 多行 paused 时，应读取最新一行的步骤要求。"""
    from app.modules.task.ai.chat.hitl_ticket import _decide_workflow
    from app.modules.task.ai.management.model import AiWorkflowRunModel
    from app.modules.task.ai.management.service import AiWorkflowService

    owner = await _admin_auth()
    run_id = f"workflow-{uuid.uuid4().hex}"
    async with async_db_session() as db, db.begin():
        for step_id in ("step-old", "step-new"):
            db.add(
                AiWorkflowRunModel(
                    workflow_id=1,
                    workflow_code="duplicate-paused-test",
                    workflow_name="重复暂停测试",
                    agno_run_id=run_id,
                    requirements=[{"step_id": step_id}],
                    session_id="session-1",
                    status="paused",
                    created_id=owner.user.id,
                )
            )
            await db.flush()

    called: list[dict] = []

    async def fake_resume(self, **kwargs):
        called.append(kwargs)
        return {"status": "paused"}

    monkeypatch.setattr(AiWorkflowService, "resume", fake_resume)
    async with async_db_session() as db:
        await _decide_workflow(owner, db, None, run_id, True)
    assert called and called[0]["step_id"] == "step-new"
