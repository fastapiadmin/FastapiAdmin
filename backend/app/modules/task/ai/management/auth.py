"""按任务执行人加载 AuthSchema，供定时 AI 任务使用。"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.core.permission import collect_role_permissions
from app.modules.system.role.model import RoleModel
from app.modules.system.user.model import UserModel


async def load_auth_for_user(user_id: int) -> AuthSchema:
    """加载用户及其角色/菜单，构造与请求一致的权限上下文。"""
    async with async_db_session() as db:
        user = (
            await db.execute(
                select(UserModel)
                .options(selectinload(UserModel.roles).selectinload(RoleModel.menus))
                .where(UserModel.id == int(user_id), UserModel.is_deleted.is_(False))
            )
        ).scalar_one_or_none()
        if user is None:
            raise ValueError(f"AI 调度任务执行人不存在: {user_id}")
        if user.status != 0:
            raise ValueError(f"AI 调度任务执行人已停用: {user_id}")
        permissions, menu_ids = collect_role_permissions(user)
        return AuthSchema(user=user, permissions=permissions, menu_ids=menu_ids)
