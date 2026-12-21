"""AI 对话用户级 Token 用量配额。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import app.modules.ai.chat.rate_limit as rate_limit
from app.common.enums import RET
from app.config.setting import settings
from app.core.exceptions import CustomException


class TokenRedis:
    """实现 Token 配额读写所需的最小 Redis 接口。"""

    def __init__(self) -> None:
        self.values: dict[str, int] = {}
        self.expires: dict[str, int] = {}

    async def get(self, key: str) -> str | None:
        value = self.values.get(key)
        return None if value is None else str(value)

    async def incrby(self, key: str, amount: int) -> int:
        self.values[key] = self.values.get(key, 0) + amount
        return self.values[key]

    async def expire(self, key: str, seconds: int) -> bool:
        self.expires[key] = seconds
        return True


async def test_token_quota_blocks_after_daily_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "AI_CHAT_TOKEN_QUOTA_PER_DAY", 100)
    redis = TokenRedis()

    await rate_limit.check_ai_chat_token_quota(redis, 7)
    await rate_limit.record_ai_chat_token_usage(redis, 7, 60)
    await rate_limit.record_ai_chat_token_usage(redis, 7, 40)
    assert await rate_limit.get_ai_chat_token_usage(redis, 7) == 100
    assert any(seconds == 86400 for seconds in redis.expires.values())

    with pytest.raises(CustomException) as exc_info:
        await rate_limit.check_ai_chat_token_quota(redis, 7)

    assert exc_info.value.code == RET.TOO_MANY_REQUESTS.code
    assert "Token" in exc_info.value.msg


async def test_token_quota_can_be_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "AI_CHAT_TOKEN_QUOTA_PER_DAY", 0)
    redis = TokenRedis()
    redis.values["ai_chat_token_quota:8:day:1"] = 999_999

    await rate_limit.check_ai_chat_token_quota(redis, 8)


async def test_record_token_usage_ignores_non_positive_and_redis_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "AI_CHAT_TOKEN_QUOTA_PER_DAY", 100)
    redis = TokenRedis()
    await rate_limit.record_ai_chat_token_usage(redis, 9, 0)
    await rate_limit.record_ai_chat_token_usage(redis, 9, -1)
    assert redis.values == {}

    class BrokenRedis:
        async def incrby(self, key: str, amount: int) -> int:
            raise RuntimeError("redis down")

    await rate_limit.record_ai_chat_token_usage(BrokenRedis(), 9, 10)  # type: ignore[arg-type]


async def test_chat_non_stream_records_total_tokens(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.chat.service as mod

    async def ensure(crud, sid):
        return "s1"

    monkeypatch.setattr(mod, "_ensure_session", ensure)

    class Crud:
        def __init__(self, *args):
            self.db = object()

        async def get_by_id(self, sid):
            return SimpleNamespace(session_data={"mode": "project", "skill_codes": [], "mcp_server_codes": []})

    monkeypatch.setattr(mod, "ChatSessionCRUD", Crud)

    class Agent:
        async def arun(self, input):
            return SimpleNamespace(
                content="hi",
                metrics=SimpleNamespace(total_tokens=123),
            )

    class Factory:
        def create_agent(self, **kwargs):
            return Agent()

    monkeypatch.setattr(mod, "AgnoFactory", Factory)

    recorded: list[tuple[object, int, int]] = []

    async def fake_record(redis, user_id, total_tokens):
        recorded.append((redis, user_id, total_tokens))

    monkeypatch.setattr(mod, "record_ai_chat_token_usage", fake_record)

    redis = object()
    svc = mod.ChatService.__new__(mod.ChatService)
    svc.auth = SimpleNamespace(user=SimpleNamespace(username="u", id=101, is_superuser=False))
    svc.redis = redis
    out = await svc.chat_non_stream("hi", None)

    assert out["response"] == "hi"
    assert recorded == [(redis, 101, 123)]


async def test_chat_query_records_completion_metrics(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.chat.service as mod

    async def ensure(crud, sid):
        return "s2"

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
                yield SimpleNamespace(content="回答")
                yield SimpleNamespace(event="TeamRunCompleted", metrics=SimpleNamespace(total_tokens=77))

            return chunks()

    class Factory:
        def create_agent(self, **kwargs):
            return Agent()

    monkeypatch.setattr(mod, "AgnoFactory", Factory)

    async def fake_get_session(self, session_id):
        return SimpleNamespace(messages=[])

    monkeypatch.setattr(mod.ChatService, "get_session", fake_get_session)

    recorded: list[tuple[object, int, int]] = []

    async def fake_record(redis, user_id, total_tokens):
        recorded.append((redis, user_id, total_tokens))

    monkeypatch.setattr(mod, "record_ai_chat_token_usage", fake_record)

    redis = object()
    svc = mod.ChatService.__new__(mod.ChatService)
    svc.auth = SimpleNamespace(user=SimpleNamespace(username="u", id=102, is_superuser=False))
    svc.redis = redis
    chunks = [chunk async for chunk in svc.chat_query(mod.ChatQuerySchema(message="hi"))]

    assert "回答" in "".join(chunks)
    assert recorded == [(redis, 102, 77)]


def test_http_ai_chat_returns_429_when_token_quota_exhausted(test_client, auth_headers, monkeypatch) -> None:
    import app.modules.ai.chat.chat_router as chat_router

    async def fake_rate_limit(redis, user_id):
        return None

    async def fake_quota(redis, user_id):
        raise CustomException(msg="今日 AI 对话 Token 用量已达上限，请明天再试", code=RET.TOO_MANY_REQUESTS.code)

    monkeypatch.setattr(chat_router, "check_ai_chat_rate_limit", fake_rate_limit)
    monkeypatch.setattr(chat_router, "check_ai_chat_token_quota", fake_quota)
    response = test_client.post("/task/ai/chat/ai-chat", json={"message": "hello"}, headers=auth_headers)

    assert response.status_code == 429
    assert response.json()["code"] == RET.TOO_MANY_REQUESTS.code
    assert "Token" in response.json()["msg"]


async def test_ws_token_quota_sends_error_without_closing(monkeypatch) -> None:
    import json

    from starlette.websockets import WebSocketDisconnect

    import app.modules.ai.chat.chat_router as chat_router

    class FakeWS:
        def __init__(self) -> None:
            self.messages = [json.dumps({"message": "hi"})]
            self.sent: list[str] = []
            self.app = SimpleNamespace(state=SimpleNamespace(redis=object()))
            self.headers = {}
            self.query_params = {}
            self.client = ("127.0.0.1", 1)

        async def accept(self, subprotocol=None):
            return None

        async def close(self, code=1000, reason=""):
            self.closed = code

        async def receive_text(self):
            if self.messages:
                return self.messages.pop(0)
            raise WebSocketDisconnect(1000)

        async def send_text(self, text):
            self.sent.append(text)

    async def auth(ws):
        return SimpleNamespace(user=SimpleNamespace(id=1, username="u", is_superuser=True), permissions=["*:*:*"]), None

    async def quota_exhausted(redis, user_id):
        raise CustomException(msg="今日 AI 对话 Token 用量已达上限，请明天再试", code=RET.TOO_MANY_REQUESTS.code)

    async def allow_rate_limit(redis, user_id):
        return None

    monkeypatch.setattr(chat_router, "websocket_authenticate", auth)
    monkeypatch.setattr(chat_router, "check_ai_chat_rate_limit", allow_rate_limit)
    monkeypatch.setattr(chat_router, "check_ai_chat_token_quota", quota_exhausted)
    ws = FakeWS()
    await chat_router.websocket_chat_controller(ws)

    assert "Token" in ws.sent[0]
    assert getattr(ws, "closed", None) is None
