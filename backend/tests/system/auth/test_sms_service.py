"""短信验证码服务回归。"""

from __future__ import annotations

import json

import pytest

from app.core.exceptions import CustomException
from app.modules.system.auth import sms_service


class FakeRedis:
    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.ttl: dict[str, int] = {}
        self.counts: dict[str, int] = {}

    async def set(self, name, value, ex=None, nx=False):
        if nx and name in self.store:
            return None
        self.store[name] = str(value)
        if ex:
            self.ttl[name] = ex
        return True

    async def get(self, key):
        return self.store.get(key)

    async def delete(self, *keys):
        for key in keys:
            self.store.pop(key, None)
        return len(keys)

    async def incr(self, key):
        self.counts[key] = self.counts.get(key, 0) + 1
        return self.counts[key]

    async def expire(self, key, seconds):
        self.ttl[key] = seconds
        return True


async def test_send_and_verify_code(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    sent: list[tuple[str, str]] = []

    async def fake_send(phone: str, code: str) -> None:
        sent.append((phone, code))

    monkeypatch.setattr(sms_service, "_aliyun_send", fake_send)
    await sms_service.SmsService.send_code(redis, "13800138000", "127.0.0.1")  # type: ignore[arg-type]
    phone, code = sent[0]
    assert phone == "13800138000" and len(code) == 6
    await sms_service.SmsService.verify_code(redis, phone, code)  # type: ignore[arg-type]
    assert "sms:code:13800138000" not in redis.store


async def test_invalid_and_attempt_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    redis.store["sms:code:13800138000"] = json.dumps({"code": "123456", "attempts": 0})

    with pytest.raises(CustomException, match="验证码错误"):
        await sms_service.SmsService.verify_code(redis, "13800138000", "000000")  # type: ignore[arg-type]

    redis.store["sms:code:13800138000"] = json.dumps({"code": "123456", "attempts": 5})
    with pytest.raises(CustomException, match="错误次数过多"):
        await sms_service.SmsService.verify_code(redis, "13800138000", "123456")  # type: ignore[arg-type]


async def test_send_rate_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    redis = FakeRedis()
    async def fake_send(phone: str, code: str) -> None:
        return None
    monkeypatch.setattr(sms_service, "_aliyun_send", fake_send)
    await sms_service.SmsService.send_code(redis, "13800138000", None)  # type: ignore[arg-type]
    with pytest.raises(CustomException, match="过于频繁"):
        await sms_service.SmsService.send_code(redis, "13800138000", None)  # type: ignore[arg-type]
