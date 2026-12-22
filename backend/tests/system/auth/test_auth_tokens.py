"""登录 token 创建/刷新/退出生命周期。"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.core.exceptions import CustomException
from app.modules.system.auth.service import LoginService


class Redis:
    def __init__(self): self.store = {}; self.deleted = []; self.expired = []
    def __await__(self): return iter(())


class RedisCURD:
    def __init__(self, redis): self.redis = redis
    async def set(self, key, value, expire): self.redis.store[key] = value
    async def get(self, key): return self.redis.store.get(key)
    async def delete(self, *keys):
        self.redis.deleted.extend(keys)
        for k in keys: self.redis.store.pop(k, None)
    async def expire(self, key, expire): self.redis.expired.append((key, expire))


def _user():
    return SimpleNamespace(id=1, username="u", name="U", password="hashed", avatar=None, is_superuser=False, status=0, dept_id=None, mobile=None, email=None, gender=0, last_login=None, roles=[])


def _patch_token(monkeypatch, user_override=None):
    import app.modules.system.auth.service as mod
    monkeypatch.setattr(mod, "RedisCURD", RedisCURD)
    monkeypatch.setattr(mod, "create_access_token", lambda payload: "tok-" + ("refresh" if payload.is_refresh else "access"))
    monkeypatch.setattr(mod, "get_client_ip", lambda request: "1.1.1.1")
    async def _loc(redis, ip): return "BJ"
    monkeypatch.setattr(mod.IpLocalUtil, "resolve_location", staticmethod(_loc))
    class U:
        def __init__(self, *a): pass
        async def get(self, **kw): return user_override if user_override is not None else _user()
    monkeypatch.setattr(mod, "UserCRUD", U)


async def test_create_token(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_token(monkeypatch)
    redis = Redis()
    req = SimpleNamespace(headers={"user-agent": "ua"}, client=SimpleNamespace(host="1.1.1.1"))
    out = await LoginService.create_token(req, redis, _user(), "pc")
    assert out.access_token == "tok-access" and out.refresh_token == "tok-refresh"
    assert len(redis.store) == 3
    stored_state = json.loads(next(v for k, v in redis.store.items() if k.startswith("refresh_token:")))
    assert stored_state["current"] != out.refresh_token, "refresh token 不应明文存 Redis"
    assert len(stored_state["current"]) == 64
    assert stored_state["family_id"]


async def test_refresh_success_and_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_token(monkeypatch)
    import app.modules.system.auth.service as mod
    redis = Redis(); sid = "s1"
    redis.store["user_session:" + sid] = json.dumps({"user_id": 1})
    redis.store["refresh_token:" + sid] = "old-refresh"
    monkeypatch.setattr(mod, "decode_access_token", lambda token: SimpleNamespace(is_refresh=True, sub=sid))
    out = await LoginService.refresh_token(object(), redis, "old-refresh")
    assert out.access_token == "tok-access"
    assert redis.store[f"refresh_token:{sid}"] != out.refresh_token, "轮换后也应存哈希"
    # 重放：存储中的 refresh 与新传入不一致，删除会话
    redis.store["user_session:s1"] = json.dumps({"user_id": 1}); redis.store["refresh_token:s1"] = "new"
    with pytest.raises(CustomException, match="失效"):
        await LoginService.refresh_token(object(), redis, "old-refresh")
    assert "user_session:s1" in redis.deleted


async def test_refresh_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_token(monkeypatch)
    import app.modules.system.auth.service as mod
    redis = Redis()
    monkeypatch.setattr(mod, "decode_access_token", lambda token: SimpleNamespace(is_refresh=False, sub="s"))
    with pytest.raises(CustomException, match="刷新令牌"):
        await LoginService.refresh_token(object(), redis, "x")
    monkeypatch.setattr(mod, "decode_access_token", lambda token: SimpleNamespace(is_refresh=True, sub="s"))
    with pytest.raises(CustomException, match="会话已过期"):
        await LoginService.refresh_token(object(), redis, "x")


async def test_logout(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_token(monkeypatch)
    import app.modules.system.auth.service as mod
    monkeypatch.setattr(mod, "decode_access_token", lambda token: SimpleNamespace(sub="s"))
    redis = Redis()
    assert await LoginService.logout(redis, "x") is True
    assert len(redis.deleted) == 3
    monkeypatch.setattr(mod, "decode_access_token", lambda token: SimpleNamespace(sub=None))
    with pytest.raises(CustomException):
        await LoginService.logout(redis, "x")


async def test_refresh_family_grace_and_replay(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch_token(monkeypatch)
    import app.modules.system.auth.service as mod
    redis = Redis()
    sid = "s1"
    monkeypatch.setattr(mod, "decode_access_token", lambda token: SimpleNamespace(is_refresh=True, sub=sid))
    redis.store["user_session:s1"] = json.dumps({"user_id": 1})
    current = LoginService._refresh_fingerprint("new-refresh")
    previous = LoginService._refresh_fingerprint("old-refresh")
    redis.store["refresh_token:s1"] = json.dumps(
        {"family_id": sid, "current": current, "previous": previous, "rotated_at": int(__import__("time").time())}
    )
    # previous 在宽限期内：并发标签页重试允许，不撤销会话
    out = await LoginService.refresh_token(object(), redis, "old-refresh")
    assert out.access_token == "tok-access"
    state = json.loads(redis.store["refresh_token:s1"])
    assert state["previous"] == current
    # 超过宽限期：旧 previous 视为重放，撤销会话
    state["rotated_at"] = int(__import__("time").time()) - mod.settings.REFRESH_TOKEN_REUSE_GRACE_SECONDS - 1
    redis.store["refresh_token:s1"] = json.dumps(state)
    redis.store["user_session:s1"] = json.dumps({"user_id": 1})
    with pytest.raises(CustomException, match="失效"):
        await LoginService.refresh_token(object(), redis, "old-refresh")
    assert "user_session:s1" in redis.deleted


async def test_single_session_revokes_all_old_sessions(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.auth.service as mod
    from app.core.redis_crud import RedisCURD

    class R:
        def __init__(self) -> None:
            self.removed: list[tuple[str, str]] = []
            self.srem_calls: list[tuple[str, tuple[str, ...]]] = []

        async def smembers(self, key):
            return {"old-1"}

        async def srem(self, key, *members):
            self.srem_calls.append((key, tuple(members)))
            for member in members:
                self.removed.append((key, member))

    deleted: list[str] = []
    delete_calls: list[list[str]] = []

    async def scan(_):
        return ["user_session:old-1", "user_session:old-2"]

    async def mget(_):
        return [
            json.dumps({"user_id": 1, "session_id": "old-1"}),
            json.dumps({"user_id": 1, "session_id": "old-2"}),
        ]

    async def delete(*keys):
        deleted.extend(keys)
        delete_calls.append(list(keys))

    monkeypatch.setattr(RedisCURD, "scan_keys", staticmethod(scan))
    monkeypatch.setattr(RedisCURD, "mget", staticmethod(mget))
    monkeypatch.setattr(RedisCURD, "delete", staticmethod(delete))
    monkeypatch.setattr(mod.settings, "MAX_SESSIONS_PER_USER", 1)
    redis = R()
    await mod.LoginService._revoke_user_sessions(redis, 1)
    assert "user_session:old-1" in deleted and "user_session:old-2" in deleted
    assert ("user_sessions:1", "old-1") in redis.removed
    assert ("user_sessions:1", "old-2") in redis.removed
    assert len(delete_calls) == 1
    assert len(redis.srem_calls) == 2
    assert dict(redis.srem_calls) == {
        "user_sessions:1": ("old-1", "old-2"),
        "online_sessions": ("old-1", "old-2"),
    }


def test_single_session_policy_bypasses_demo(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.auth.service as mod
    monkeypatch.setattr(mod.settings, "MAX_SESSIONS_PER_USER", 1)
    monkeypatch.setattr(mod.settings, "SINGLE_SESSION_BYPASS_DEMO", True)
    assert mod.LoginService.single_session_enforced(demo_enabled=True) is False
    assert mod.LoginService.single_session_enforced(demo_enabled=False) is True
    monkeypatch.setattr(mod.settings, "SINGLE_SESSION_BYPASS_DEMO", False)
    assert mod.LoginService.single_session_enforced(demo_enabled=True) is True
