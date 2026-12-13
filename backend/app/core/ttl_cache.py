"""进程内 TTL 缓存。

只用于可短时陈旧、且写路径可主动失效的运行时数据；不要用它缓存权限/会话等
必须强一致的跨请求状态。
"""

from __future__ import annotations

import time
from collections.abc import Hashable


class TTLCache[T]:
    """线程/协程内使用的简单 TTL 字典缓存。

    ``ttl <= 0`` 表示不缓存，``get`` 始终返回 ``None``。
    """

    def __init__(self, ttl: float) -> None:
        self.ttl = max(0.0, float(ttl))
        self._entries: dict[Hashable, tuple[float, T]] = {}

    def get(self, key: Hashable) -> T | None:
        entry = self._entries.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if expires_at > time.monotonic():
            return value
        self._entries.pop(key, None)
        return None

    def set(self, key: Hashable, value: T) -> None:
        if self.ttl <= 0:
            self._entries.pop(key, None)
            return
        self._entries[key] = (time.monotonic() + self.ttl, value)

    def invalidate(self, key: Hashable | None = None) -> None:
        if key is None:
            self._entries.clear()
        else:
            self._entries.pop(key, None)
