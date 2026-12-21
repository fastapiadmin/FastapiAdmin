"""在线用户服务分支测试（fake Redis/DB）。"""

from __future__ import annotations

import json
from datetime import datetime
from types import SimpleNamespace

import pytest

from app.modules.monitor.online.service import OnlineService

pytestmark = pytest.mark.asyncio


async def test_online_list_and_filters(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD
    from app.modules.monitor.online.schema import OnlineQueryParam
    sessions = {
        "a": json.dumps({"user_id": 1, "name": "Alice", "ipaddr": "1.1.1.1", "login_location": "Beijing", "login_time": "1"}),
        "b": json.dumps({"user_id": 2, "name": "Bob", "ipaddr": "2.2.2.2", "login_location": "Shanghai", "login_time": "2"}),
    }
    async def scan(_pattern): return [b"user_session:a", b"user_session:b"]
    async def mget(_keys): return [sessions["a"], sessions["b"]]
    async def delete(*_keys): pass
    async def exists(_key): return True
    monkeypatch.setattr(RedisCURD, "exists", staticmethod(exists))
    monkeypatch.setattr(RedisCURD, "scan_keys", staticmethod(scan))
    monkeypatch.setattr(RedisCURD, "mget", staticmethod(mget))
    monkeypatch.setattr(RedisCURD, "delete", staticmethod(delete))
    online = await OnlineService.get_online_list(object())
    assert [x["name"] for x in online] == ["Bob", "Alice"]
    assert [x["name"] for x in await OnlineService.get_current_user_sessions(object(), 1)] == ["Alice"]
    # query filters: name / ip / location
    q = OnlineQueryParam(name="ali")
    assert [x["name"] for x in await OnlineService.get_online_list(object(), q)] == ["Alice"]
    q2 = OnlineQueryParam(ipaddr="2.2.2.2")
    assert [x["name"] for x in await OnlineService.get_online_list(object(), q2)] == ["Bob"]
    q3 = OnlineQueryParam(login_location="bei")
    assert [x["name"] for x in await OnlineService.get_online_list(object(), q3)] == ["Alice"]
    assert await OnlineService.get_online_list(object(), OnlineQueryParam(name="zzz")) == []


async def test_current_user_sessions_uses_user_index(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD

    class FakeRedis:
        async def smembers(self, key):
            if key == "online_sessions":
                return {b"a", b"b"}
            if key == "user_sessions:7":
                return {b"a"}
            return set()

    async def mget(keys):
        assert keys == ["user_session:a"]
        return [json.dumps({"user_id": 7, "name": "Alice", "session_id": "a", "login_time": "1"})]

    async def exists(_key):
        return True

    async def get(key):
        return "1" if key.endswith(":ready") else None

    monkeypatch.setattr(RedisCURD, "mget", staticmethod(mget))
    monkeypatch.setattr(RedisCURD, "exists", staticmethod(exists))
    monkeypatch.setattr(RedisCURD, "get", staticmethod(get))

    result = await OnlineService.get_current_user_sessions(FakeRedis(), 7)  # type: ignore[arg-type]

    assert [item["session_id"] for item in result] == ["a"]


async def test_online_invalid_token_cleanup(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD
    deleted = []
    async def scan(_): return ["user_session:x"]
    async def mget(_): return ["bad"]
    async def delete(*keys): deleted.extend(keys)
    async def exists(_key): return True
    monkeypatch.setattr(RedisCURD, "exists", staticmethod(exists))
    monkeypatch.setattr(RedisCURD, "scan_keys", staticmethod(scan))
    monkeypatch.setattr(RedisCURD, "mget", staticmethod(mget))
    monkeypatch.setattr(RedisCURD, "delete", staticmethod(delete))
    assert await OnlineService.get_online_list(object()) == []
    assert len(deleted) == 3


async def test_delete_clear_online(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD
    calls = []
    async def delete(*keys): calls.append(("delete", keys))
    async def clear(*keys): calls.append(("clear", keys))
    monkeypatch.setattr(RedisCURD, "delete", staticmethod(delete))
    monkeypatch.setattr(RedisCURD, "clear", staticmethod(clear))
    await OnlineService.delete_online(object(), "sid")
    await OnlineService.clear_online(object())
    assert len(calls) == 9


async def test_build_login_trend(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import timedelta

    from app.modules.monitor.online.service import OnlineService as S
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    week = today - timedelta(days=6)

    class DB:
        def __init__(self): self.i = 0
        async def execute(self, stmt):
            self.i += 1
            if self.i == 1:
                return SimpleNamespace(all=lambda: [SimpleNamespace(day=__import__("datetime").date.today().isoformat(), logins=2, unique_users=1)])
            return SimpleNamespace(all=lambda: [SimpleNamespace(day=__import__("datetime").date.today().isoformat(), new_users=3)])

    trend = await S._build_login_trend(DB(), today_start=today, week_start=week)
    assert len(trend) == 7
    assert trend[-1].day == __import__("datetime").date.today().isoformat() and trend[-1].logins == 2 and trend[-1].new_users == 3


async def test_dashboard_stats(monkeypatch: pytest.MonkeyPatch) -> None:
    from datetime import datetime

    from app.modules.monitor.online.service import OnlineService
    async def online(_redis, db=None): return [{"id": 1}, {"id": 2}]
    monkeypatch.setattr(OnlineService, "get_online_list", staticmethod(online))

    class Result:
        def __init__(self, value=None, rows=None):
            self.value = value
            self.rows = rows or []
        def scalar(self): return self.value
        def all(self): return self.rows

    class DB:
        def __init__(self): self.calls = 0
        async def execute(self, stmt):
            self.calls += 1
            if self.calls == 1: return Result(3)
            if self.calls == 2: return Result(2)
            if self.calls == 3: return Result(5)
            if self.calls == 4: return Result(4)
            if self.calls == 5:
                return Result(rows=[SimpleNamespace(username="u", status=1, created_time=datetime(2026, 1, 1), login_ip="1", login_location="x")])
            if self.calls == 6:
                return Result(rows=[SimpleNamespace(day=__import__("datetime").date.today().isoformat(), logins=2, unique_users=1)])
            return Result(rows=[SimpleNamespace(day=__import__("datetime").date.today().isoformat(), new_users=1)])

    result = await OnlineService.get_dashboard_stats(DB(), object())
    assert result.online_users == 2 and result.total_users == 3
    assert result.today_login_count == 5 and result.today_unique_users == 4
    assert len(result.recent_logins) == 1 and result.login_trend[-1].day == __import__("datetime").date.today().isoformat()


async def test_online_missing_session_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD
    async def scan(_): return ["user_session:x"]
    async def mget(_): return [None]
    async def delete(*_): pass
    monkeypatch.setattr(RedisCURD, "scan_keys", staticmethod(scan))
    monkeypatch.setattr(RedisCURD, "mget", staticmethod(mget))
    monkeypatch.setattr(RedisCURD, "delete", staticmethod(delete))
    assert await OnlineService.get_online_list(object()) == []


async def test_online_list_uses_index_without_scan(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD

    class FakeRedis:
        async def smembers(self, key):
            assert key == "online_sessions"
            return {b"a"}

        async def sadd(self, *args):
            raise AssertionError("ready 索引不应重建")

        async def srem(self, *args):
            return None

        async def exists(self, key):
            return True

    async def no_scan(*args, **kwargs):
        raise AssertionError("已建立索引时不应全量 SCAN")

    async def get(key):
        if key == "online_sessions:ready":
            return "1"
        return None

    async def mget(keys):
        assert keys == ["user_session:a"]
        return [json.dumps({"user_id": 1, "name": "Alice", "session_id": "a"})]

    monkeypatch.setattr(RedisCURD, "get", staticmethod(get))
    monkeypatch.setattr(RedisCURD, "mget", staticmethod(mget))
    monkeypatch.setattr(RedisCURD, "scan_keys", staticmethod(no_scan))
    result = await OnlineService.get_online_list(FakeRedis())  # type: ignore[arg-type]
    assert [item["name"] for item in result] == ["Alice"]


async def test_online_list_batches_access_token_checks(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD

    mget_calls = []
    removed = []

    class FakeRedis:
        async def smembers(self, key):
            return {b"a", b"b"}

        async def srem(self, *args):
            removed.extend(args)

        async def mget(self, *keys):
            mget_calls.append(keys)
            if keys and keys[0].startswith("access_token:"):
                return [b"token" if key.endswith(":a") else None for key in keys]
            return [
                json.dumps(
                    {
                        "user_id": 1 if key.endswith(":a") else 2,
                        "session_id": key.split(":")[-1],
                        "login_time": "1" if key.endswith(":a") else "2",
                    }
                )
                for key in keys
            ]

    async def get(key):
        return "1" if key.endswith(":ready") else None

    monkeypatch.setattr(RedisCURD, "get", staticmethod(get))
    result = await OnlineService.get_online_list(FakeRedis())  # type: ignore[arg-type]

    assert [item["session_id"] for item in result] == ["a"]
    assert "b" in removed
    assert len(mget_calls) == 2
    assert len(mget_calls[1]) == 2 and all(k.startswith("access_token:") for k in mget_calls[1])
