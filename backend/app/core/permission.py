from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.core.base_schema import AuthSchema
from app.core.logger import logger


def collect_role_permissions(user: Any) -> tuple[list[str], list[int]]:
    """从已加载的用户/角色/菜单对象收集启用权限。

    纯函数：不查询数据库，只读取 ORM 对象属性；超管返回空权限（由 is_superuser 放行）。
    角色、菜单均过滤 status=0 且未软删除，供登录快照与每请求鉴权共用。
    """
    permissions: list[str] = []
    menu_ids: list[int] = []
    if getattr(user, "is_superuser", False):
        return permissions, menu_ids

    for role in getattr(user, "roles", None) or []:
        if not role or getattr(role, "status", 0) != 0 or getattr(role, "is_deleted", False):
            continue
        for menu in getattr(role, "menus", None) or []:
            if not menu or getattr(menu, "status", 0) != 0 or getattr(menu, "is_deleted", False):
                continue
            menu_ids.append(menu.id)
            permission = getattr(menu, "permission", None)
            if permission:
                permissions.append(permission)
    return permissions, menu_ids

class Permission:
    """为业务模型提供数据权限过滤功能"""

    # 数据权限常量定义，提高代码可读性
    DATA_SCOPE_SELF = 1  # 仅本人数据
    DATA_SCOPE_DEPT_AND_CHILD = 2  # 本部门及以下数据
    DATA_SCOPE_ALL = 3  # 全部数据
    DATA_SCOPE_CUSTOM = 4  # 自定义部门及子部门

    def __init__(self, model: Any, auth: AuthSchema, db: AsyncSession) -> None:
        self.model = model
        self.auth = auth
        self.db = db

    async def filter_query(self, query: Any) -> Any:
        condition = await self._permission_condition()
        return query.where(condition) if condition is not None else query

    async def _permission_condition(self) -> ColumnElement | None:
        if not self.auth.user or not self.auth.user.id:
            return None

        if self.auth.user.is_superuser:
            return None

        return await self._filter_by_data_scope()

    async def _filter_by_data_scope(self) -> ColumnElement | None:
        if not hasattr(self.model, "created_id"):
            return None
        if not self.auth.user or not self.auth.user.id:
            return None

        data_scopes = await self._load_user_data_scopes()

        if self.DATA_SCOPE_ALL in data_scopes:
            return None

        accessible_dept_ids = await self._get_accessible_dept_ids(data_scopes)

        if accessible_dept_ids:
            if self.model.__name__ == "UserModel" and hasattr(self.model, "dept_id"):
                dept_id_attr = getattr(self.model, "dept_id", None)
                if dept_id_attr is not None:
                    return dept_id_attr.in_(list(accessible_dept_ids))

            creator_rel = getattr(self.model, "created_by", None)
            creator_dept_col = Permission._relationship_column(creator_rel, "dept_id")
            if creator_rel is not None and creator_dept_col is not None:
                return creator_rel.has(creator_dept_col.in_(list(accessible_dept_ids)))

            created_id_attr = getattr(self.model, "created_id", None)
            if created_id_attr is not None and self.auth.user and self.auth.user.id:
                return created_id_attr == self.auth.user.id
            return None

        if self.DATA_SCOPE_SELF in data_scopes:
            if self.model.__name__ == "UserModel":
                id_attr = getattr(self.model, "id", None)
                if id_attr is not None and self.auth.user and self.auth.user.id:
                    return id_attr == self.auth.user.id
            created_id_attr = getattr(self.model, "created_id", None)
            if created_id_attr is not None and self.auth.user and self.auth.user.id:
                return created_id_attr == self.auth.user.id
            return None

        created_id_attr = getattr(self.model, "created_id", None)
        if created_id_attr is not None and self.auth.user and self.auth.user.id:
            return created_id_attr == self.auth.user.id
        return None

    @staticmethod
    def _relationship_column(rel: Any, column: str) -> Any | None:
        """取关系目标映射上的列对象（目标模型经 mapper 反射获得，与具体业务模型解耦）。"""
        try:
            target_model = rel.property.mapper.class_
        except (AttributeError, TypeError):
            return None
        if not hasattr(target_model, column):
            return None
        try:
            return getattr(target_model, column)
        except Exception:
            return None

    async def _load_user_data_scopes(self) -> set[int]:
        """读取当前用户角色的数据权限范围集合（data_scope 值）。"""
        cached = getattr(self.auth, "_data_scope_cache", None)
        if cached is not None:
            return cached
        from sqlalchemy import text

        rows = (
            await self.db.execute(
                text(
                    "SELECT r.data_scope FROM sys_role r "
                    "JOIN sys_user_roles ur ON ur.role_id = r.id "
                    "WHERE ur.user_id = :uid AND r.status = 0 AND r.is_deleted = false"
                ),
                {"uid": self.auth.user.id},
            )
        ).all()
        result = {int(row[0]) for row in rows}
        setattr(self.auth, "_data_scope_cache", result)
        return result

    async def _get_accessible_dept_ids(self, data_scopes: set) -> set[int]:
        cached = getattr(self.auth, "_accessible_dept_ids_cache", None)
        if cached is not None:
            return cached
        accessible_dept_ids = set()
        user_dept_id = getattr(self.auth.user, "dept_id", None)

        if self.DATA_SCOPE_DEPT_AND_CHILD in data_scopes and user_dept_id is not None:
            try:
                accessible_dept_ids.update(await self._load_dept_children(user_dept_id))
            except Exception as e:
                # 降级为「仅本部门」（最小授权），留日志避免子部门越权范围被静默扩大/缩小不可见
                logger.warning(f"子部门数据权限计算失败，降级为本部门范围: {e}")
                accessible_dept_ids.add(user_dept_id)

        if self.DATA_SCOPE_CUSTOM in data_scopes:
            selected = await self._load_custom_dept_ids()
            for dept_id in selected:
                try:
                    accessible_dept_ids.update(await self._load_dept_children(dept_id))
                except Exception as e:
                    logger.warning(f"自定义部门数据权限计算失败，跳过该部门 {dept_id}: {e}")

        setattr(self.auth, "_accessible_dept_ids_cache", accessible_dept_ids)
        return accessible_dept_ids

    async def _load_custom_dept_ids(self) -> set[int]:
        """读取当前用户角色配置的自定义部门 ID 集合。"""
        from sqlalchemy import text

        rows = (
            await self.db.execute(
                text(
                    "SELECT r.data_scope_depts FROM sys_role r "
                    "JOIN sys_user_roles ur ON ur.role_id = r.id "
                    "WHERE ur.user_id = :uid AND r.data_scope = 4 "
                    "AND r.status = 0 AND r.is_deleted = false"
                ),
                {"uid": self.auth.user.id},
            )
        ).all()
        result: set[int] = set()
        for row in rows:
            value = row[0]
            if isinstance(value, str):
                import json

                try:
                    value = json.loads(value)
                except (TypeError, ValueError):
                    value = []
            if isinstance(value, list):
                result.update(int(item) for item in value if str(item).isdigit())
        return result

    async def _load_dept_children(self, dept_id: int) -> set[int]:
        """按部门树计算某部门的子部门 ID 集合（含自身）。"""
        from sqlalchemy import text

        children = getattr(self.auth, "_dept_adjacency_cache", None)
        if children is None:
            rows = (
                await self.db.execute(
                    text("SELECT id, parent_id FROM sys_dept WHERE is_deleted = false")
                )
            ).all()
            children = {}
            for row in rows:
                parent = row[1]
                if parent is not None:
                    children.setdefault(int(parent), []).append(int(row[0]))
            setattr(self.auth, "_dept_adjacency_cache", children)
        result: set[int] = set()
        stack = [dept_id]
        while stack:
            current = stack.pop()
            if current in result:
                continue
            result.add(current)
            stack.extend(children.get(current, []))
        return result
