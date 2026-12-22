"""AI 对话用户级限流与消息长度保护。"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

import app.modules.ai.chat.rate_limit as rate_limit
from app.common.enums import RET
from app.config.setting import settings
from app.core.exceptions import CustomException
from app.modules.ai.chat.schema import AiChatRequestSchema, ChatQuerySchema


class FakeRedis:
    """实现限流所需的最小 Redis 接口。"""

    def __init__(self) -> None:
        self.counts: dict[str, int] = {}
        self.expires: dict[str, int] = {}

    async def incr(self, key: str) -> int:
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key: str, seconds: int) -> bool:
        self.expires[key] = seconds
        return True


async def test_minute_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "AI_CHAT_RATE_LIMIT_PER_MINUTE", 2)
    monkeypatch.setattr(settings, "AI_CHAT_RATE_LIMIT_PER_DAY", 100)
    redis = FakeRedis()

    await rate_limit.check_ai_chat_rate_limit(redis, 7)
    await rate_limit.check_ai_chat_rate_limit(redis, 7)
    with pytest.raises(CustomException) as exc_info:
        await rate_limit.check_ai_chat_rate_limit(redis, 7)

    assert exc_info.value.code == RET.TOO_MANY_REQUESTS.code
    assert "频繁" in exc_info.value.msg
    assert any(seconds == 60 for seconds in redis.expires.values())


async def test_day_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "AI_CHAT_RATE_LIMIT_PER_MINUTE", 100)
    monkeypatch.setattr(settings, "AI_CHAT_RATE_LIMIT_PER_DAY", 2)
    redis = FakeRedis()

    for _ in range(2):
        await rate_limit.check_ai_chat_rate_limit(redis, 8)
    with pytest.raises(CustomException) as exc_info:
        await rate_limit.check_ai_chat_rate_limit(redis, 8)

    assert exc_info.value.code == RET.TOO_MANY_REQUESTS.code
    assert "今日" in exc_info.value.msg
    assert any(seconds == 86400 for seconds in redis.expires.values())


async def test_redis_error_fails_open(monkeypatch: pytest.MonkeyPatch) -> None:
    class BrokenRedis:
        async def incr(self, key: str) -> int:
            raise RuntimeError("redis down")

    monkeypatch.setattr(settings, "AI_CHAT_RATE_LIMIT_PER_MINUTE", 1)
    monkeypatch.setattr(settings, "AI_CHAT_RATE_LIMIT_PER_DAY", 1)
    await rate_limit.check_ai_chat_rate_limit(BrokenRedis(), 9)  # type: ignore[arg-type]


@pytest.mark.parametrize("schema", [AiChatRequestSchema, ChatQuerySchema])
def test_chat_message_max_length(schema) -> None:
    max_length = settings.AI_CHAT_MAX_MESSAGE_LENGTH
    assert max_length > 0
    schema(message="a" * max_length)
    with pytest.raises(ValidationError):
        schema(message="a" * (max_length + 1))


def test_http_ai_chat_returns_429_when_rate_limited(test_client, auth_headers, monkeypatch) -> None:
    import app.modules.ai.chat.chat_router as chat_router

    async def fake_limit(redis, user_id):
        raise CustomException(msg="AI 对话请求过于频繁，请稍后再试", code=RET.TOO_MANY_REQUESTS.code)

    monkeypatch.setattr(chat_router, "check_ai_chat_rate_limit", fake_limit)
    response = test_client.post(
        "/task/ai/chat/ai-chat",
        json={"message": "hello"},
        headers=auth_headers,
    )

    assert response.status_code == 429
    assert response.json()["code"] == RET.TOO_MANY_REQUESTS.code
