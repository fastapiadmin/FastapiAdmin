"""运行时配置短 TTL 缓存与主动失效。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import app.core.middlewares as M


def _request(redis=None):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(redis=redis or object())))


@pytest.mark.asyncio
async def test_runtime_config_cached_and_invalidated(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def load(_request):
        nonlocal calls
        calls += 1
        return {"demo": calls}

    monkeypatch.setattr(M.RequestLogMiddleware, "_load_config", staticmethod(load))
    M.invalidate_runtime_config_cache()
    request = _request()
    first = await M.load_runtime_config(request)
    second = await M.load_runtime_config(request)
    assert first == second == {"demo": 1}
    assert calls == 1

    M.invalidate_runtime_config_cache()
    third = await M.load_runtime_config(request)
    assert third == {"demo": 2}
    assert calls == 2


@pytest.mark.asyncio
async def test_runtime_config_cache_does_not_hit_stale_redis_id(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0

    async def load(_request):
        nonlocal calls
        calls += 1
        return {"demo": calls}

    monkeypatch.setattr(M.RequestLogMiddleware, "_load_config", staticmethod(load))
    M.invalidate_runtime_config_cache()
    request = _request()
    redis = request.app.state.redis
    # 模拟旧对象回收后 id 被新 Redis 实例复用：旧缓存项必须视为未命中。
    M._runtime_config_cache.set(id(redis), (object(), {"demo": "stale"}))
    assert await M.load_runtime_config(request) == {"demo": 1}
    assert await M.load_runtime_config(request) == {"demo": 1}
    assert calls == 1
