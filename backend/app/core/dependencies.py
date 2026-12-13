import hashlib
import json
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import Depends, Request, Security, WebSocket
from redis.asyncio.client import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.common.enums import RET, RedisInitKeyConfig
from app.config.setting import settings
from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.database import async_db_session
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.permission import collect_role_permissions
from app.core.permission_cache import get_permission_cache, set_permission_cache
from app.core.redis_crud import RedisCURD
from app.core.security import OAuth2Schema, decode_access_token


async def db_getter() -> AsyncGenerator[AsyncSession, None]:
    """数据库会话 — 请求级生命周期管理。

    一个 HTTP 请求内所有 SQL 共享同一个事务：要么全成功，要么全失败。
    读操作也走这个事务（牺牲一点 MVCC 隔离换取读已写一致性）。
    """
    async with async_db_session() as session, session.begin():
        yield session


async def redis_getter(request: Request) -> Redis:
    """获取Redis连接

    参数:
    - request (Request): 请求对象

    返回:
    - Redis: Redis连接
    """
    return request.app.state.redis


async def get_current_user(
    db: AsyncSession = Depends(db_getter),
    redis: Redis = Depends(redis_getter),
    token: str = Depends(OAuth2Schema),
) -> AuthSchema:
    """获取当前用户"""
    return await _authenticate(token, db, redis)


WS_TOKEN_SUBPROTOCOL = "access_token"


def get_websocket_token(websocket: WebSocket) -> tuple[str | None, str | None]:
    """解析 WebSocket 握手携带的令牌。

    优先读取 Sec-WebSocket-Protocol 中的 "access_token.<jwt>"：令牌不出现在 URL 中，
    不会进入网关/服务的 access log。小程序等无法自定义子协议的客户端仍可用 ?token= 兜底。

    参数:
    - websocket (WebSocket): WebSocket 连接对象。

    返回:
    - tuple[str | None, str | None]: (令牌, 握手需回显的子协议)；无令牌时返回 (None, None)。
    """
    for proto in websocket.headers.get("sec-websocket-protocol", "").split(","):
        proto = proto.strip()
        if proto.startswith(f"{WS_TOKEN_SUBPROTOCOL}."):
            token = proto[len(f"{WS_TOKEN_SUBPROTOCOL}.") :]
            if token:
                return token, WS_TOKEN_SUBPROTOCOL
    return websocket.query_params.get("token"), None


async def websocket_authenticate(websocket: WebSocket) -> tuple[AuthSchema, str | None]:
    """WebSocket 握手认证：解析令牌并校验，失败抛 CustomException。

    返回:
    - tuple[AuthSchema, str | None]: (认证信息, 握手需回显的子协议)。
    """
    token, subprotocol = get_websocket_token(websocket)
    if not token:
        raise CustomException(msg="未提供认证令牌")
    async with async_db_session() as db:
        auth = await _authenticate(token, db, websocket.app.state.redis)
    return auth, subprotocol


async def _authenticate(
    token: str,
    db: AsyncSession,
    redis: Redis,
) -> AuthSchema:
    """核心认证逻辑（HTTP 与 WebSocket 共享）"""
    if not token:
        raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)

    # 处理Bearer token（兼容无空格/无前缀输入，避免 IndexError）
    if token.startswith("Bearer"):
        token = token[len("Bearer") :].strip()
        if not token:
            raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)

    # Access JWT 始终校验 exp：短有效期由客户端 refresh 续期，session 只负责撤销与滑动空闲续期
    payload = decode_access_token(token, verify_exp=True)
    if not payload or payload.is_refresh:
        raise CustomException(msg="非法凭证", code=RET.INVALID_CREDENTIALS.code)

    session_id = payload.sub
    if not session_id:
        raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)

    session_key = f"{RedisInitKeyConfig.USER_SESSION.key}:{session_id}"
    raw = await RedisCURD(redis).get(session_key)
    if not raw:
        raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)
    user_info = json.loads(raw)

    # 校验 session 数据完整性
    if not user_info.get("session_id"):
        raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)

    # 滑动过期续期：以 USER_SESSION 为存活判据与续期主体，且受绝对上限约束
    if settings.TOKEN_SLIDING_EXPIRE:
        crud = RedisCURD(redis)
        session_ttl = await crud.ttl(key=session_key)
        if session_ttl == -1:
            # 历史数据无 TTL：补设兜底过期，防止永不过期的会话
            await crud.expire(key=session_key, expire=settings.REFRESH_TOKEN_EXPIRE_SECONDS)
        elif session_ttl > 0 and session_ttl < settings.REFRESH_TOKEN_EXPIRE_SECONDS // 2:
            created_at = user_info.get("created_at")
            expired = False
            if created_at:
                try:
                    age = (datetime.now(UTC) - datetime.fromisoformat(str(created_at))).total_seconds()
                    expired = age >= settings.SESSION_MAX_LIFETIME_SECONDS
                except ValueError:
                    expired = True
            else:
                # 存量会话无 created_at：补写当前时间作为兜底起点，不误杀在线用户
                user_info["created_at"] = datetime.now(UTC).isoformat()
                await crud.set(
                    key=session_key,
                    value=json.dumps(user_info, ensure_ascii=False, default=str),
                    expire=settings.REFRESH_TOKEN_EXPIRE_SECONDS,
                )
            if expired:
                await crud.delete(session_key)
                raise CustomException(msg="会话超过最大存活时长，请重新登录", code=RET.UNAUTHORIZED.code)
            # 续期必须落在存活判据（USER_SESSION）上，否则续期无效、判据形同虚设
            await crud.expire(key=session_key, expire=settings.REFRESH_TOKEN_EXPIRE_SECONDS)
            await crud.expire(
                key=f"{RedisInitKeyConfig.REFRESH_TOKEN.key}:{session_id}",
                expire=settings.REFRESH_TOKEN_EXPIRE_SECONDS,
            )

    username = user_info.get("user_name")
    if not username:
        raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)

    user_status = user_info.get("user_status", 0)
    user_id = user_info.get("user_id")

    if user_status == 1:
        raise CustomException(msg="用户已被停用", code=RET.UNAUTHORIZED.code)

    if not user_id:
        raise CustomException(msg="认证已失效", code=RET.UNAUTHORIZED.code)

    # 每请求查库校验用户仍存在且未删除：token 只证明签发时身份，不证明现在。
    from app.modules.system.role.model import RoleModel  # 延迟导入：core 导入期不依赖业务层
    from app.modules.system.user.model import UserModel

    cached_permissions = await get_permission_cache(redis, user_id)
    user_stmt = select(UserModel).where(
        UserModel.id == user_id, UserModel.is_deleted == False  # noqa: E712
    )
    if cached_permissions is None:
        user_stmt = user_stmt.options(selectinload(UserModel.roles).selectinload(RoleModel.menus))
    user_obj = (await db.execute(user_stmt)).scalars().first()
    if not user_obj:
        raise CustomException(msg="用户不存在", code=RET.UNAUTHORIZED.code)

    crud = RedisCURD(redis)

    # 停用状态以数据库为准，避免旧会话继续使用
    if user_obj.status == 1:
        await _revoke_session(crud, session_id)
        raise CustomException(msg="用户已被停用", code=RET.UNAUTHORIZED.code)

    # 密码变更后旧会话立即失效：比较数据库密码哈希指纹
    pwd_fingerprint = hashlib.sha256(user_obj.password.encode()).hexdigest()
    if user_info.get("pwd_fingerprint") and user_info["pwd_fingerprint"] != pwd_fingerprint:
        await _revoke_session(crud, session_id)
        raise CustomException(msg="密码已变更，请重新登录", code=RET.UNAUTHORIZED.code)

    if cached_permissions is None:
        # 缓存未命中时重算，并写入短 TTL 缓存；写操作会主动失效。
        live_permissions, live_menu_ids = collect_role_permissions(user_obj)
        await set_permission_cache(redis, user_id, live_permissions, live_menu_ids)
    else:
        live_permissions, live_menu_ids = cached_permissions

    # 同步会话快照：权限、状态、资料变化后在线列表和后续请求都拿到新值
    snapshot = {
        "is_superuser": user_obj.is_superuser,
        "user_status": user_obj.status,
        "name": user_obj.name,
        "user_name": user_obj.username,
        "dept_id": user_obj.dept_id,
        "mobile": user_obj.mobile,
        "email": user_obj.email,
        "gender": user_obj.gender,
        "avatar": user_obj.avatar,
        "permissions": live_permissions,
        "menu_ids": live_menu_ids,
        "pwd_fingerprint": pwd_fingerprint,
    }
    if any(user_info.get(key) != value for key, value in snapshot.items()):
        user_info.update(snapshot)
        session_ttl = await crud.ttl(key=session_key)
        await crud.set(
            key=session_key,
            value=json.dumps(user_info, ensure_ascii=False, default=str),
            expire=session_ttl if session_ttl and session_ttl > 0 else settings.REFRESH_TOKEN_EXPIRE_SECONDS,
        )

    user = CoreUserSchema.model_validate(user_obj)
    return AuthSchema(
        user=user,
        permissions=live_permissions,
        menu_ids=live_menu_ids,
    )


async def _revoke_session(crud: RedisCURD, session_id: str) -> None:
    """删除会话相关的三类 Redis 键。"""
    for key in (
        f"{RedisInitKeyConfig.USER_SESSION.key}:{session_id}",
        f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:{session_id}",
        f"{RedisInitKeyConfig.REFRESH_TOKEN.key}:{session_id}",
    ):
        await crud.delete(key)


class AuthPermission:
    """权限验证类"""

    def __init__(
        self,
        permissions: list[str] | None = None,
    ) -> None:
        """初始化权限验证

        参数:
        - permissions (list[str] | None): 权限标识列表。
        """
        self.permissions = permissions or []

    async def __call__(self, auth: AuthSchema = Depends(get_current_user)) -> AuthSchema:
        """调用权限验证

        参数:
        - auth (AuthSchema): 认证信息对象。

        返回:
        - AuthSchema: 已认证的权限信息对象。
        """
        user = auth.user
        if user.id is None or user.is_superuser:
            return auth

        if not self.permissions:
            return auth

        if "*" in self.permissions or "*:*:*" in self.permissions:
            return auth

        user_permissions = set[Any](auth.permissions)

        if not user_permissions:
            raise CustomException(msg="无权限操作", code=RET.FORBIDDEN.code)

        if not any(perm in user_permissions for perm in self.permissions):
            logger.error(f"用户缺少任何所需的权限: {self.permissions}")
            raise CustomException(msg="无权限操作", code=RET.NO_PERMISSION.code)

        return auth

# 全局可复用的 Annotated 依赖别名：
# - 需要依赖返回值时作为参数类型
# - 只校验不需要返回值时放进 dependencies=[...]
CurrentUser = Annotated[AuthSchema, Depends(get_current_user)]
Database = Annotated[AsyncSession, Depends(db_getter)]
RedisClient = Annotated[Redis, Depends(redis_getter)]


def require_permission(*permissions: str) -> Any:
    """只校验权限、不注入返回值的全局依赖别名。"""
    return Annotated[None, Security(AuthPermission(list(permissions)))]


def auth_permission(*permissions: str) -> Any:
    """校验权限并注入 AuthSchema 的全局依赖别名。"""
    return Annotated[AuthSchema, Security(AuthPermission(list(permissions)))]
