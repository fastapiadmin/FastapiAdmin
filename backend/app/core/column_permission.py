"""列权限：读取角色配置并按字段映射脱敏响应。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def load_allowed_columns(
    db: AsyncSession,
    user: Any,
    path: str,
) -> set[str] | None:
    """返回当前用户在指定页面的允许列；None 表示未配置、不限制。

    多个角色的列权限取并集。只有显式配置了该 path 的角色才触发限制，
    避免历史角色没有 column_permissions 时被意外清空字段。
    """
    if getattr(user, "is_superuser", False):
        return None
    user_id = getattr(user, "id", None)
    if not user_id or not hasattr(db, "execute"):
        return None
    rows = (
        await db.execute(
            text(
                "SELECT r.column_permissions FROM sys_role r "
                "JOIN sys_user_roles ur ON ur.role_id = r.id "
                "WHERE ur.user_id = :uid AND r.status = 0 AND r.is_deleted = false"
            ),
            {"uid": user_id},
        )
    ).all()
    allowed: set[str] = set()
    configured = False
    for (value,) in rows:
        if isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                continue
        if not isinstance(value, dict) or path not in value:
            continue
        configured = True
        columns = value.get(path) or []
        if isinstance(columns, list):
            allowed.update(str(item) for item in columns)
    return allowed if configured else None


def apply_column_mask(
    item: Any,
    allowed: set[str] | None,
    mapping: dict[str, tuple[str, ...]],
) -> None:
    """把未授权 column key 对应字段置为 None；allowed 为 None 时不处理。"""
    if allowed is None:
        return
    for key, fields in mapping.items():
        if key in allowed:
            continue
        for field in fields:
            if isinstance(item, dict):
                if field in item:
                    item[field] = None
            elif hasattr(item, field):
                setattr(item, field, None)
