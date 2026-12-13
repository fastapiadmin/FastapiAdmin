"""泛型 TTL 缓存基础行为。"""

from app.core.ttl_cache import TTLCache


def test_ttl_cache_set_get_invalidate() -> None:
    cache = TTLCache[dict](10)
    cache.set("a", {"x": 1})
    assert cache.get("a") == {"x": 1}
    cache.invalidate("a")
    assert cache.get("a") is None


def test_ttl_cache_zero_disables() -> None:
    cache = TTLCache[str](0)
    cache.set("a", "x")
    assert cache.get("a") is None
