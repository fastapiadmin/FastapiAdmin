"""会话记忆隔离：真实 Agno SQLite、Team 和成员，仅截断对外运行及审批副作用。"""

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from agno.db.sqlite import AsyncSqliteDb
from agno.run.base import RunStatus
from agno.team import Team

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.modules.task.ai.chat import crud
from app.modules.task.ai.chat.schema import (
    ChatQuerySchema,
    ChatSessionCreateSchema,
    ChatSessionQueryParam,
    ChatSessionUpdateSchema,
)
from app.modules.task.ai.chat.service import ChatService
from app.modules.task.ai.tools import write_tools

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def chat(tmp_path, monkeypatch):
    db = AsyncSqliteDb(db_file=str(tmp_path / "memory.db"))
    monkeypatch.setattr(crud, "_get_agno_db", lambda: db)
    monkeypatch.setattr(settings, "AI_ENABLE_USER_MEMORY", True)
    monkeypatch.setattr(settings, "AI_ENABLE_SESSION_SUMMARY", True)
    monkeypatch.setattr(settings, "AI_ENABLE_REASONING", False)
    auth = SimpleNamespace(
        user=SimpleNamespace(id=1, username="alice", is_superuser=False), permissions=["module_task:ai:chat:create"]
    )
    teams = []

    async def stream():
        yield SimpleNamespace(content="ok")

    async def reply():
        return SimpleNamespace(content="ok", status=RunStatus.completed)

    def run(team, **kwargs):
        team.initialize_team()
        teams.append(team)
        return stream() if kwargs.get("stream") else reply()

    async def resume(team, *, requirements, **kwargs):
        team.initialize_team()
        teams.append(team)
        tool = requirements[0].tool_execution
        tool.result = "ok"
        return SimpleNamespace(content="ok", status=RunStatus.completed, tools=[tool])

    monkeypatch.setattr(Team, "arun", run)
    monkeypatch.setattr(Team, "acontinue_run", resume)
    try:
        await db._create_all_tables()
        yield ChatService(auth), teams
    finally:
        await db.db_engine.dispose()


def _assert_isolated(team):
    assert team.add_history_to_context and team.enable_session_summaries and team.add_session_summary_to_context
    assert team.members
    for agent in (team, *team.members):
        assert agent.update_memory_on_run is False
        assert not agent.add_memories_to_context
        assert not agent.enable_agentic_memory
        assert agent.memory_manager is None
        for tool in agent.tools or []:
            names = [getattr(tool, "name", ""), getattr(tool, "__name__", ""), *getattr(tool, "functions", {})]
            assert not any("memor" in str(name).lower() for name in names)


async def test_disabled_choice_survives_rename_refresh_and_list(chat):
    service, _ = chat
    created = await service.create(ChatSessionCreateSchema(title="独立", disable_memory=True))
    sid = created.session_id
    await service.update(sid, ChatSessionUpdateSchema(title="重命名"))
    refreshed = ChatService(service.auth)
    detail = await refreshed.get_session(sid)
    page = await refreshed.page(1, 10, ChatSessionQueryParam())
    assert detail.title == "重命名"
    assert [item.model_dump().get("disable_memory") for item in (created, detail, *page.items)] == [True, True, True]


async def test_old_requests_restore_memory_per_session_in_both_chat_paths(chat):
    service, teams = chat
    sid = (await service.create(ChatSessionCreateSchema(title="独立", disable_memory=True))).session_id
    query = ChatQuerySchema(message="hi", session_id=sid)
    assert [chunk async for chunk in service.chat_query(query)] == ["ok"]
    team = teams[-1]
    session = await team.aget_session(session_id=sid, user_id="alice")
    await team.asave_session(session)
    assert (await service.chat_non_stream("hi", None))["response"] == "ok"
    assert (await service.chat_non_stream("hi", sid))["response"] == "ok"
    first, inherited, restored = teams
    assert inherited.update_memory_on_run and inherited.add_memories_to_context
    _assert_isolated(first)
    _assert_isolated(restored)


async def test_approval_rebuild_uses_persisted_memory_policy(chat):
    service, teams = chat
    sid = (await service.create(ChatSessionCreateSchema(title="审批", disable_memory=True))).session_id
    operation = {"tool_name": "create_ticket", "tool_call_id": "call-1", "requires_confirmation": True}
    payload = {
        "session_id": sid,
        "run_id": "run-1",
        "tool_name": "create_ticket",
        "requirements": [{"tool_execution": operation}],
    }
    result = await write_tools._confirm_native(service.auth, AsyncMock(), "approval-1", payload)
    assert result["status"] == "success"
    _assert_isolated(teams[0])


async def test_legacy_session_inherits_platform_and_rejects_another_owner(chat, monkeypatch):
    service, teams = chat
    store = crud.ChatSessionCRUD(service.auth)
    session = await store.create(ChatSessionCreateSchema(title="旧会话"))
    session.metadata = None
    await store.db.upsert_session(session=session)
    sid = session.session_id
    assert (await service.chat_non_stream("hi", sid))["response"] == "ok"
    assert teams[-1].update_memory_on_run is True
    monkeypatch.setattr(settings, "AI_ENABLE_USER_MEMORY", False)
    assert (await service.chat_non_stream("hi", sid))["response"] == "ok"
    _assert_isolated(teams[-1])
    service.auth.user.username = "bob"
    with pytest.raises(CustomException):
        await service.chat_non_stream("hi", sid)
    assert len(teams) == 2
    assert (await service.create(ChatSessionCreateSchema(title="默认"))).model_dump().get("disable_memory") is False
