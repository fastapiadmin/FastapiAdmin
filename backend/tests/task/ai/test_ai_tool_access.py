"""旧连接和暂停恢复都不能复用历史授权。"""

import asyncio
from contextlib import nullcontext
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock

import pytest
from agno.exceptions import StopAgentRun
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core import database
from app.modules.system.ticket.model import TicketModel
from app.modules.task.ai.chat import crud, service
from app.modules.task.ai.chat.approval_model import AiToolApprovalModel
from app.modules.task.ai.management import auth as identity
from app.modules.task.ai.tools import audit, registry, write_tools

READ = "module_system:user:query"
WRITE = "module_task:ai:chat:create"
CHAT = "module_task:ai:chat:query"


def actor(*permissions, uid=7, admin=False):
    return NS(user=NS(id=uid, username=f"u{uid}", is_superuser=admin), permissions=list(permissions))


@pytest.fixture
def logs(monkeypatch):
    rows = []
    monkeypatch.setattr(audit, "async_db_session", lambda: nullcontext(NS(begin=nullcontext, add=rows.append)))
    return rows


@pytest.mark.parametrize("disabled", [True, False])
async def test_old_connection_cannot_read_after_revocation(monkeypatch, logs, disabled):
    old = actor(CHAT, READ)
    tool = next(t for t in service.ChatService(old, None)._chat_tools(True) if getattr(t, "__name__", "") == "list_users")
    execute = AsyncMock(return_value=NS(items=[]))
    monkeypatch.setattr(registry, "async_db_session", nullcontext)
    monkeypatch.setattr(registry, "UserService", Mock(return_value=NS(page=execute)))
    load = AsyncMock(return_value=actor(CHAT), side_effect=ValueError("disabled") if disabled else None)
    monkeypatch.setattr(identity, "load_auth_for_user", load)
    result = await tool()
    execute.assert_not_awaited()
    assert result["error_code"] == logs[0].response_code == 403
    fresh = actor(CHAT, READ)
    load.side_effect = None
    load.return_value = fresh
    assert await tool() == []
    assert registry.UserService.call_args.args[0] is fresh


async def test_write_rechecks_and_omits_sensitive_values(monkeypatch, logs):
    handler = AsyncMock(return_value={"content": "private"})
    spec = write_tools.WRITE_TOOLS["add_ticket_comment"]
    monkeypatch.setitem(write_tools.WRITE_TOOLS, spec.name, replace(spec, handler=handler))
    tool = next(t for t in write_tools.build_native_tools(actor(WRITE)) if t.name == spec.name)
    load = AsyncMock(return_value=actor(CHAT))
    monkeypatch.setattr(identity, "load_auth_for_user", load)
    with pytest.raises(StopAgentRun):
        await tool.entrypoint(ticket_id=1, content="private")
    handler.assert_not_awaited()
    fresh = actor(CHAT, WRITE)
    load.return_value = fresh
    await tool.entrypoint(ticket_id=1, content="private")
    assert handler.await_args.args[0] is fresh
    handler.side_effect = asyncio.CancelledError()
    with pytest.raises(asyncio.CancelledError):
        await tool.entrypoint(ticket_id=1, content="private")
    handler.side_effect = RuntimeError("private")
    with pytest.raises(StopAgentRun):
        await tool.entrypoint(ticket_id=1, content="private")
    assert [log.response_code for log in logs] == [403, 200, 499, 500]
    assert all("private" not in row.request_payload + row.response_json for row in logs)


@pytest.fixture
async def sessions(monkeypatch):
    engine = create_async_engine("sqlite+aiosqlite://")
    try:
        async with engine.begin() as conn:
            for model in [AiToolApprovalModel, TicketModel]:
                await conn.run_sync(model.__table__.create)
        factory = async_sessionmaker(engine, expire_on_commit=False)
        monkeypatch.setattr(database, "async_db_session", factory)
        async with factory.begin() as db:
            db.add(TicketModel(id=1, title="AI", created_id=7))
            db.add(
                AiToolApprovalModel(
                    id=1,
                    user_id=7,
                    ticket_id=1,
                    agno_run_id="r",
                    session_id="s",
                    tool_name="create_ticket",
                    arguments={"title": "private"},
                    expires_at=datetime.now(UTC) + timedelta(minutes=5),
                    requirements=[{"tool_execution": {"tool_name": "create_ticket", "tool_call_id": "c", "requires_confirmation": True}}],
                )
            )
        yield factory
    finally:
        await engine.dispose()


@pytest.mark.parametrize("reason", ["mixed", "unknown", "disabled", "revoked", "agent", "mcp", "approved"])
async def test_admin_confirmation_as_owner_and_durable_denial(monkeypatch, sessions, logs, reason):
    admin = actor(uid=1, admin=True)
    owner = actor(CHAT, WRITE)
    load = AsyncMock(return_value=owner)
    monkeypatch.setattr(identity, "load_auth_for_user", load)
    if reason == "disabled":
        load.side_effect = ValueError("disabled")
    if reason == "revoked":
        owner.permissions.remove(WRITE)
    extra = {"mixed": "pause_scheduled_job", "unknown": "missing", "mcp": "mcp_disabled_write"}.get(reason)
    if extra:
        async with sessions.begin() as db:
            row = await db.get(AiToolApprovalModel, 1)
            row.requirements = [*row.requirements, {"tool_execution": {"tool_name": extra, "requires_confirmation": True}}]
    config = {"tool_keys": []} if reason == "agent" else None
    extensions = {"skills": None, "mcp_tools": [], "mcp_toolkits": [], "tool_hooks": []}
    monkeypatch.setattr(service.ChatService, "_prepare_chat", AsyncMock(return_value=("project", config, extensions)))
    monkeypatch.setattr(crud, "ChatSessionCRUD", Mock(return_value=NS(db=None)))
    execute = AsyncMock(return_value=NS(status="COMPLETED", content="ok", tools=[NS(tool_call_id="c", tool_name="create_ticket", result="ok")]))
    create = Mock(return_value=NS(acontinue_run=execute))
    monkeypatch.setattr(service.AgnoFactory, "create_agent", create)

    async def update_ticket(self, id, data):
        ticket = await self.db.get(TicketModel, id)
        ticket.status = data.status

    monkeypatch.setattr(write_tools.TicketService, "update", update_ticket)
    approved = reason == "approved"
    with nullcontext() if approved else pytest.raises(PermissionError):
        await write_tools.confirm_tool(admin, AsyncMock(), "r")
    if approved:
        execute.assert_awaited_once()
        assert create.call_args.kwargs["user_id"] == "u7"
    else:
        execute.assert_not_awaited()
        assert logs[-1].response_code == 403
    assert "private" not in logs[-1].request_payload
    load.side_effect = None
    load.return_value = actor(CHAT, WRITE, "module_task:cronjob:job:task")
    with pytest.raises(ValueError):
        await write_tools.confirm_tool(owner, AsyncMock(), "r")
    assert execute.await_count == int(approved)
    async with sessions() as db:
        row = await db.get(AiToolApprovalModel, 1)
        assert row.status == ("approved" if approved else "rejected")
        assert row.resolved_at is not None
        assert await db.scalar(select(TicketModel.status)) == (2 if approved else 3)


@pytest.mark.parametrize("case", ["error", "cancelled", "paused", "denied", "failed", "missing", "ok"])
async def test_continuation_requires_successful_member_execution(monkeypatch, sessions, logs, case):
    from agno.models.response import ToolExecution
    from agno.run.agent import RunOutput
    from agno.run.base import RunStatus
    from agno.run.team import TeamRunOutput
    from agno.tools.function import Function, FunctionCall

    async def action():
        if case == "denied":
            raise PermissionError("private")
        if case == "failed":
            raise RuntimeError("private")
        return "ok"

    call = FunctionCall(function=Function(name="create_ticket", entrypoint=action), call_id="c")
    execution = await call.aexecute()
    failed = execution.status == "failure"
    assert failed == (case in {"denied", "failed"})
    tool = ToolExecution(tool_name="create_ticket", tool_call_id="c", tool_call_error=failed, result="private")
    output = TeamRunOutput(
        status=getattr(RunStatus, case, RunStatus.completed), content="private",
        tools=[ToolExecution(tool_name="create_ticket", tool_call_id="old", tool_call_error=True)],
        member_responses=[RunOutput(status=RunStatus.completed, tools=[] if case == "missing" else [tool])],
    )
    owner = actor(CHAT, WRITE)
    monkeypatch.setattr(identity, "load_auth_for_user", AsyncMock(return_value=owner))
    extensions = {"skills": None, "mcp_tools": [], "mcp_toolkits": [], "tool_hooks": []}
    monkeypatch.setattr(service.ChatService, "_prepare_chat", AsyncMock(return_value=("project", None, extensions)))
    monkeypatch.setattr(crud, "ChatSessionCRUD", Mock(return_value=NS(db=None)))
    monkeypatch.setattr(service.AgnoFactory, "create_agent", Mock(return_value=NS(acontinue_run=AsyncMock(return_value=output))))

    async def update_ticket(self, id, data):
        ticket = await self.db.get(TicketModel, id)
        ticket.status = data.status

    monkeypatch.setattr(write_tools.TicketService, "update", update_ticket)
    if case == "ok":
        assert (await write_tools.confirm_tool(owner, AsyncMock(), "r"))["status"] == "success"
    else:
        with pytest.raises(ValueError) as exc:
            await write_tools.confirm_tool(owner, AsyncMock(), "r")
        assert "private" not in str(exc.value)
    assert "private" not in logs[-1].response_json
    async with sessions() as db:
        assert await db.scalar(select(AiToolApprovalModel.status)) == ("approved" if case == "ok" else "rejected")
        assert await db.scalar(select(TicketModel.status)) == (2 if case == "ok" else 3)


async def test_mcp_policy_revocation_after_registration(monkeypatch, logs):
    import sys

    server = NS(code="demo", transport="sse", url="https://example.invalid", timeout_seconds=3, tool_permissions={"send": WRITE}, allowed_tools=["send"], confirm_tools=[])
    result = Mock()
    result.scalars.return_value.all.return_value = [server]
    result.scalar_one_or_none.return_value = server
    monkeypatch.setattr(database, "async_db_session", lambda: nullcontext(NS(execute=AsyncMock(return_value=result))))
    monkeypatch.setitem(sys.modules, "agno.tools.mcp", NS(MCPTools=Mock()))
    old = actor(CHAT, WRITE, "module_task:ai:mcp:query")
    chat = service.ChatService(old, None)
    extensions = await chat._build_agent_extensions(None, "s", True, ["demo"])
    execute = AsyncMock(return_value="private")
    load = AsyncMock(return_value=actor(CHAT, "module_task:ai:mcp:query"))
    monkeypatch.setattr(identity, "load_auth_for_user", load)
    hook = extensions["tool_hooks"][0]
    with pytest.raises(StopAgentRun):
        await hook("mcp_demo_send", execute, {})
    execute.assert_not_awaited()
    assert logs[-1].response_code == 403
    load.return_value = old
    assert await hook("mcp_demo_send", execute, {}) == "private"
    assert "private" not in logs[-1].response_json
    bound = await chat._build_agent_extensions({"code": "expert", "mcp_server_codes": ["demo"]}, "s", True)
    monkeypatch.setattr(service.ChatService, "_load_agent_config", AsyncMock(return_value={"mcp_server_codes": []}))
    with pytest.raises(StopAgentRun):
        await bound["tool_hooks"][0]("mcp_demo_send", execute, {})
    execute.assert_awaited_once()


@pytest.mark.parametrize("reason", ["chat", "agent"])
async def test_bound_tools_recheck_chat_and_agent(monkeypatch, logs, reason):
    from agno.tools.function import FunctionCall

    owner = actor(CHAT, READ, WRITE)
    monkeypatch.setattr(identity, "load_auth_for_user", AsyncMock(return_value=owner if reason == "agent" else actor(READ, WRITE)))
    monkeypatch.setattr(service.ChatService, "_load_agent_config", AsyncMock(return_value={"tool_keys": []}))
    monkeypatch.setattr(registry, "UserService", Mock(return_value=NS(page=AsyncMock(return_value=NS(items=[])))))
    handler = AsyncMock()
    spec = write_tools.WRITE_TOOLS["add_ticket_comment"]
    monkeypatch.setitem(write_tools.WRITE_TOOLS, spec.name, replace(spec, handler=handler))
    tools = service.ChatService(owner, None)._chat_tools(True, agent_code="expert" if reason == "agent" else None)
    read = next(t for t in tools if getattr(t, "__name__", None) == "list_users")
    write = next(t for t in tools if getattr(t, "name", None) == spec.name)
    assert (await read())["error_code"] == 403
    call = FunctionCall(function=write, arguments={"ticket_id": 1, "content": "private"})
    with pytest.raises(StopAgentRun) as exc:
        await call.aexecute()
    assert "private" not in str(exc.value)
    handler.assert_not_awaited()
    registry.UserService.assert_not_called()
