"""鉴权权限缓存。

只缓存 permissions / menu_ids，用户状态、密码指纹、数据权限仍实时查库。
所有角色、菜单、用户角色、状态、密码写操作调用 clear_permission_cache，
避免权限变更后旧缓存继续放行。
"""

from __future__ import annotations

import json
from typing import Any

from redis.asyncio.client import Redis

from app.core.logger import logger
from app.core.redis_crud import RedisCURD

_PREFIX = "auth:permission:"
_TTL_SECONDS = 300
_redis: Redis | None = None


def bind_permission_cache_redis(redis: Redis | None) -> None:
    global _redis
    _redis = redis


async def get_permission_cache(redis: Redis, user_id: int) -> tuple[list[str], list[int]] | None:
    try:
        raw = await RedisCURD(redis).get(f"{_PREFIX}{user_id}")
        if not raw:
            return None
        payload = json.loads(raw)
        permissions = [str(item) for item in payload.get("permissions", [])]
        menu_ids = [int(item) for item in payload.get("menu_ids", [])]
        return permissions, menu_ids
    except Exception as exc:
        logger.warning(f"读取权限缓存失败，回退数据库: {exc}")
        return None


async def set_permission_cache(redis: Redis, user_id: int, permissions: list[str], menu_ids: list[int]) -> None:
    try:
        await RedisCURD(redis).set(
            key=f"{_PREFIX}{user_id}",
            value=json.dumps({"permissions": permissions, "menu_ids": menu_ids}, ensure_ascii=False),
            expire=_TTL_SECONDS,
        )
    except Exception as exc:
        logger.warning(f"写入权限缓存失败: {exc}")


async def clear_permission_cache(user_id: int | None = None) -> None:
    """清理权限缓存；角色/菜单变更清全部，单用户变更可只清该用户。"""
    if _redis is None:
        return
    try:
        if user_id is not None:
            await RedisCURD(_redis).delete(f"{_PREFIX}{user_id}")
            return
        keys = await RedisCURD(_redis).scan_keys(f"{_PREFIX}*")
        if keys:
            await RedisCURD(_redis).delete(*keys)
    except Exception as exc:
        logger.warning(f"清理权限缓存失败: {exc}")
