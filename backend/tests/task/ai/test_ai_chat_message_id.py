"""AI 流式回答结束时回传服务端消息 ID 的标记测试。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.modules.task.ai.chat.schema import ChatQuerySchema
from app.modules.task.ai.chat.service import ChatService


async def _collect(gen) -> list[str]:
    return [chunk async for chunk in gen]


async def test_chat_query_emits_message_id_marker(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.task.ai.chat.service as mod

    async def ensure(crud, sid):
        return "session-id"

    monkeypatch.setattr(mod, "_ensure_session", ensure)

    class Crud:
        def __init__(self, *args):
            self.db = object()

        async def get_by_id(self, sid):
            return SimpleNamespace(session_data={"mode": "project", "skill_codes": [], "mcp_server_codes": []})

    monkeypatch.setattr(mod, "ChatSessionCRUD", Crud)

    class Agent:
        def arun(self, **kwargs):
            async def chunks():
                yield SimpleNamespace(content="回答内容")

            return chunks()

    class Factory:
        def create_agent(self, **kwargs):
            return Agent()

    monkeypatch.setattr(mod, "AgnoFactory", Factory)

    async def fake_get_session(self, session_id):
        return SimpleNamespace(
            messages=[
                SimpleNamespace(role="user", id="user-msg-1"),
                SimpleNamespace(role="assistant", id="assistant-msg-1"),
            ]
        )

    monkeypatch.setattr(ChatService, "get_session", fake_get_session)

    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(user=SimpleNamespace(username="u", id=1, is_superuser=False))
    svc.redis = None

    chunks = await _collect(svc.chat_query(ChatQuerySchema(message="hi")))
    assert "回答内容" in "".join(chunks)
    assert chunks[-1] == f"{mod._MESSAGE_ID_START}assistant-msg-1{mod._MESSAGE_ID_END}"


async def test_chat_query_skips_marker_without_assistant_message(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.task.ai.chat.service as mod

    async def ensure(crud, sid):
        return "session-id"

    monkeypatch.setattr(mod, "_ensure_session", ensure)

    class Crud:
        def __init__(self, *args):
            self.db = object()

        async def get_by_id(self, sid):
            return SimpleNamespace(session_data={"mode": "project", "skill_codes": [], "mcp_server_codes": []})

    monkeypatch.setattr(mod, "ChatSessionCRUD", Crud)

    class Agent:
        def arun(self, **kwargs):
            async def chunks():
                yield SimpleNamespace(content="回答内容")

            return chunks()

    class Factory:
        def create_agent(self, **kwargs):
            return Agent()

    monkeypatch.setattr(mod, "AgnoFactory", Factory)

    async def fake_get_session(self, session_id):
        return SimpleNamespace(messages=[SimpleNamespace(role="user", id="user-msg-1")])

    monkeypatch.setattr(ChatService, "get_session", fake_get_session)

    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(user=SimpleNamespace(username="u", id=1, is_superuser=False))
    svc.redis = None

    chunks = await _collect(svc.chat_query(ChatQuerySchema(message="hi")))
    assert "回答内容" in "".join(chunks)
    assert all(mod._MESSAGE_ID_START not in chunk for chunk in chunks)
