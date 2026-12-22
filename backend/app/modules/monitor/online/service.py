import json
from datetime import date, datetime, timedelta

from redis.asyncio.client import Redis
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import RedisInitKeyConfig
from app.core.logger import logger
from app.core.redis_crud import RedisCURD
from app.modules.system.log.model import LoginLogModel
from app.modules.system.user.model import UserModel

from .schema import (
    DashboardStatsSchema,
    LoginRecordItem,
    LoginTrendItem,
    OnlineOverviewSchema,
    OnlineQueryParam,
    RecentLoginItem,
)


class OnlineService:
    """在线用户管理模块服务层"""

    _ONLINE_INDEX = f"{RedisInitKeyConfig.ONLINE_SESSIONS.key}"
    _ONLINE_READY = f"{RedisInitKeyConfig.ONLINE_SESSIONS.key}:ready"

    @staticmethod
    async def _members(redis: Redis) -> list[str] | None:
        try:
            values = await redis.smembers(OnlineService._ONLINE_INDEX)
        except (AttributeError, TypeError):
            return None
        except Exception:
            logger.exception("读取在线索引失败，回退 SCAN")
            return None
        return [v.decode() if isinstance(v, bytes) else str(v) for v in (values or [])]

    @staticmethod
    async def _sadd(redis: Redis, *session_ids: str) -> None:
        if not session_ids:
            return
        try:
            await redis.sadd(OnlineService._ONLINE_INDEX, *session_ids)
        except (AttributeError, TypeError):
            pass
        except Exception:
            logger.exception("写入在线索引失败（不影响登录）")

    @staticmethod
    async def _srem(redis: Redis, *session_ids: str) -> None:
        if not session_ids:
            return
        try:
            await redis.srem(OnlineService._ONLINE_INDEX, *session_ids)
        except (AttributeError, TypeError):
            pass
        except Exception:
            logger.exception("移除在线索引失败（不影响会话操作）")

    @staticmethod
    async def _scan_session_ids(redis: Redis) -> list[str]:
        keys = await RedisCURD(redis).scan_keys(f"{RedisInitKeyConfig.USER_SESSION.key}:*")
        return [k.decode() if isinstance(k, bytes) else str(k) for k in keys]

    @staticmethod
    async def _rebuild_index(redis: Redis, keys: list[str]) -> None:
        ids = [key.split(":")[-1] for key in keys]
        await OnlineService._sadd(redis, *ids)
        await RedisCURD(redis).set(OnlineService._ONLINE_READY, "1")

    @staticmethod
    async def _access_token_flags(redis: Redis, session_ids: list[str]) -> dict[str, bool] | None:
        """一次 MGET 判断多个会话的 access token 是否仍在；客户端不支持时由调用方回退。"""
        token_keys = [f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:{sid}" for sid in session_ids]
        mget = getattr(redis, "mget", None)
        if not token_keys or not callable(mget):
            return None
        try:
            values = await mget(*token_keys)
        except Exception:
            logger.exception("批量读取访问令牌失败")
            return None
        if not isinstance(values, (list, tuple)) or len(values) != len(token_keys):
            return None
        return {
            sid: bool(value)
            for sid, value in zip(session_ids, values, strict=True)
        }

    @staticmethod
    async def get_online_list(
        redis: Redis,
        search: OnlineQueryParam | None = None,
        db: AsyncSession | None = None,
        only_session_ids: set[str] | None = None,
    ) -> list[dict]:
        members = await OnlineService._members(redis)
        ready = await RedisCURD(redis).get(OnlineService._ONLINE_READY)
        if members is None:
            # 测试替身/极旧客户端：退回 SCAN
            keys = await OnlineService._scan_session_ids(redis)
        elif not ready or not members:
            # 上线后首次访问/索引被清空：回填已有 USER_SESSION，之后只读索引
            scanned = await OnlineService._scan_session_ids(redis)
            if scanned:
                await OnlineService._rebuild_index(redis, scanned)
            else:
                await RedisCURD(redis).set(OnlineService._ONLINE_READY, "1")
            keys = list(dict.fromkeys(scanned + [f"{RedisInitKeyConfig.USER_SESSION.key}:{sid}" for sid in members]))
        else:
            keys = [f"{RedisInitKeyConfig.USER_SESSION.key}:{sid}" for sid in members]
        key_strings = [key.decode() if isinstance(key, bytes) else str(key) for key in keys]
        session_ids = [key.split(":")[-1] for key in key_strings]
        if only_session_ids is not None:
            selected = [
                (key, sid)
                for key, sid in zip(key_strings, session_ids, strict=True)
                if sid in only_session_ids
            ]
            key_strings = [key for key, _ in selected]
            session_ids = [sid for _, sid in selected]
            keys = key_strings
            if not keys:
                return []
        sessions = await RedisCURD(redis).mget(keys)
        token_flags = await OnlineService._access_token_flags(redis, session_ids)
        online_users: list[dict] = []
        stale_session_ids: list[str] = []
        stale_keys: list[str] = []
        for key_str, session_id, raw in zip(key_strings, session_ids, sessions, strict=True):
            if not raw:
                stale_session_ids.append(session_id)
                continue
            # 只把 access token 仍有效的会话视为“在线”。
            # USER_SESSION/REFRESH_TOKEN 可以存活 7 天，若只看它们会把已退出或
            # 长时间无活动的刷新会话一直算作在线，造成“81 个在线、实际 1 人”的假象。
            if token_flags is not None:
                token_alive = token_flags.get(session_id, False)
            else:
                token_alive = bool(
                    await RedisCURD(redis).exists(f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:{session_id}")
                )
            if not token_alive:
                stale_session_ids.append(session_id)
                continue
            try:
                data = json.loads(raw)
                if not data.get("session_id"):
                    data["session_id"] = session_id
                online_users.append(data)
            except Exception:
                # 会话 JSON 损坏：清理同一会话的关联键
                stale_session_ids.append(session_id)
                stale_keys.extend(
                    [
                        key_str,
                        f"{RedisInitKeyConfig.REFRESH_TOKEN.key}:{session_id}",
                        f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:{session_id}",
                    ]
                )
                continue
        if stale_session_ids:
            await OnlineService._srem(redis, *stale_session_ids)
        if stale_keys:
            await RedisCURD(redis).delete(*stale_keys)

        # 在线列表展示实时用户资料，避免昵称/手机号等仍显示登录时的快照
        if db is not None and online_users:
            user_ids = {item.get("user_id") for item in online_users if item.get("user_id")}
            users = (
                await db.execute(
                    select(UserModel).where(
                        UserModel.id.in_(user_ids), UserModel.is_deleted.is_(False)
                    )
                )
            ).scalars().all()
            user_map = {user.id: user for user in users}
            cleaned: list[dict] = []
            removed_session_ids: list[str] = []
            removed_keys: list[str] = []
            for item in online_users:
                live = user_map.get(item.get("user_id"))
                if live is None:
                    session_id = item.get("session_id")
                    if session_id:
                        removed_session_ids.append(session_id)
                        removed_keys.extend(
                            [
                                f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:{session_id}",
                                f"{RedisInitKeyConfig.REFRESH_TOKEN.key}:{session_id}",
                                f"{RedisInitKeyConfig.USER_SESSION.key}:{session_id}",
                            ]
                        )
                    continue
                item.update(
                    {
                        "name": live.name,
                        "user_name": live.username,
                        "mobile": live.mobile,
                        "email": live.email,
                        "avatar": live.avatar,
                        "user_status": live.status,
                        "dept_id": live.dept_id,
                        "is_superuser": live.is_superuser,
                    }
                )
                cleaned.append(item)
            if removed_keys:
                await RedisCURD(redis).delete(*removed_keys)
            if removed_session_ids:
                await OnlineService._srem(redis, *removed_session_ids)
            online_users = cleaned

        if search:
            def _kw(value: object) -> str:
                if isinstance(value, tuple) and len(value) > 1:
                    return str(value[1]).strip("%")
                return str(value).strip("%")

            if search.name:
                kw = _kw(search.name).lower()
                online_users = [item for item in online_users if kw in item.get("name", "").lower()]
            if search.ipaddr:
                kw = _kw(search.ipaddr)
                online_users = [item for item in online_users if kw in item.get("ipaddr", "")]
            if search.login_location:
                kw = _kw(search.login_location).lower()
                online_users = [
                    item for item in online_users
                    if kw in item.get("login_location", "").lower()
                ]

        # 会话刚创建或旧会话可能没有 login_time，不能拿 None 参与字符串比较
        online_users.sort(key=lambda x: x.get("login_time") or "", reverse=True)

        # 在线列表是公开运维视图：裁剪内部会话字段，避免 pwd_fingerprint/权限快照等外泄。
        public_fields = (
            "session_id", "user_id", "is_superuser", "user_status", "name", "user_name",
            "dept_id", "mobile", "email", "gender", "avatar", "ipaddr", "login_location",
            "os", "browser", "login_time", "login_type",
        )
        return [{key: item.get(key) for key in public_fields} for item in online_users]

    @staticmethod
    async def get_current_user_sessions(
        redis: Redis, user_id: int, db: AsyncSession | None = None
    ) -> list[dict]:
        """获取当前用户的在线会话列表；优先只处理用户会话索引中的会话。"""
        try:
            members = await redis.smembers(f"{RedisInitKeyConfig.USER_SESSIONS.key}:{user_id}")
        except (AttributeError, TypeError):
            members = None
        except Exception:
            logger.exception("读取用户会话索引失败，回退全量在线列表")
            members = None
        session_ids = {
            member.decode() if isinstance(member, bytes) else str(member)
            for member in (members or [])
        }
        if session_ids:
            sessions = await OnlineService.get_online_list(
                redis, db=db, only_session_ids=session_ids
            )
            return [s for s in sessions if s.get("user_id") == user_id]
        all_online = await OnlineService.get_online_list(redis, db=db)
        return [s for s in all_online if s.get("user_id") == user_id]

    @staticmethod
    async def delete_online(redis: Redis, session_id: str) -> None:
        session_key = f"{RedisInitKeyConfig.USER_SESSION.key}:{session_id}"
        raw_session = await RedisCURD(redis).get(session_key)
        user_id = None
        if raw_session:
            try:
                user_id = json.loads(raw_session).get("user_id")
            except Exception:
                user_id = None
        if user_id:
            try:
                await redis.srem(f"{RedisInitKeyConfig.USER_SESSIONS.key}:{user_id}", session_id)
            except (AttributeError, TypeError):
                pass
        await OnlineService._srem(redis, session_id)
        await RedisCURD(redis).delete(f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:{session_id}")
        await RedisCURD(redis).delete(f"{RedisInitKeyConfig.REFRESH_TOKEN.key}:{session_id}")
        await RedisCURD(redis).delete(f"{RedisInitKeyConfig.USER_SESSION.key}:{session_id}")
        logger.info(f"强制下线用户会话: {session_id}")

    @staticmethod
    async def clear_online(redis: Redis) -> None:
        await OnlineService._srem(redis, *await OnlineService._members(redis) or [])
        await RedisCURD(redis).delete(OnlineService._ONLINE_INDEX)
        await RedisCURD(redis).delete(OnlineService._ONLINE_READY)
        await RedisCURD(redis).clear(f"{RedisInitKeyConfig.ACCESS_TOKEN.key}:*")
        await RedisCURD(redis).clear(f"{RedisInitKeyConfig.REFRESH_TOKEN.key}:*")
        await RedisCURD(redis).clear(f"{RedisInitKeyConfig.USER_SESSION.key}:*")
        await RedisCURD(redis).clear(f"{RedisInitKeyConfig.USER_SESSIONS.key}:*")
        logger.info("清除所有在线用户会话成功")

    @staticmethod
    async def get_overview(db: AsyncSession, redis: Redis) -> OnlineOverviewSchema:
        """在线页概览：活跃会话来自 Redis，登录统计来自登录日志。"""
        sessions = await OnlineService.get_online_list(redis, db=db)
        online_users = len({item.get("user_id") for item in sessions if item.get("user_id")})

        today_start = datetime.combine(date.today(), datetime.min.time())
        week_start = today_start - timedelta(days=6)

        def _count(*conditions) -> object:
            return select(func.count()).select_from(LoginLogModel).where(*conditions)

        today_login = (await db.execute(_count(LoginLogModel.created_time >= today_start))).scalar() or 0
        today_unique = (
            await db.execute(
                select(func.count(func.distinct(LoginLogModel.username))).select_from(LoginLogModel).where(
                    LoginLogModel.created_time >= today_start,
                    LoginLogModel.status == 1,
                )
            )
        ).scalar() or 0
        today_failed = (
            await db.execute(_count(LoginLogModel.created_time >= today_start, LoginLogModel.status == 2))
        ).scalar() or 0
        week_new = (
            await db.execute(
                select(func.count()).select_from(UserModel).where(
                    UserModel.is_deleted.is_(False),
                    UserModel.created_time >= week_start,
                )
            )
        ).scalar() or 0

        return OnlineOverviewSchema(
            online_sessions=len(sessions),
            online_users=online_users,
            today_login_count=today_login,
            today_unique_users=today_unique,
            today_failed_count=today_failed,
            week_new_users=week_new,
        )

    @staticmethod
    async def get_login_records(
        db: AsyncSession,
        *,
        page_no: int,
        page_size: int,
        username: str | None = None,
    ) -> tuple[list[LoginRecordItem], int]:
        """分页查询登录日志，只读展示。"""
        conditions = [LoginLogModel.is_deleted.is_(False)]
        if username:
            conditions.append(LoginLogModel.username.like(f"%{username.strip()}%"))

        total = (
            await db.execute(select(func.count()).select_from(LoginLogModel).where(*conditions))
        ).scalar() or 0
        rows = (
            await db.execute(
                select(LoginLogModel)
                .where(*conditions)
                .order_by(LoginLogModel.created_time.desc(), LoginLogModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).scalars().all()
        items = [
            LoginRecordItem(
                id=row.id,
                username=row.username,
                status=row.status,
                login_ip=row.login_ip,
                login_location=row.login_location,
                request_os=row.request_os,
                request_browser=row.request_browser,
                msg=row.msg,
                created_time=row.created_time,
            )
            for row in rows
        ]
        return items, total

    @staticmethod
    async def get_dashboard_stats(db: AsyncSession, redis: Redis) -> DashboardStatsSchema:
        """获取仪表盘统计数据"""
        today_start = datetime.combine(date.today(), datetime.min.time())
        # trend 要求「含今天共 7 天」，所以起点是 6 天前，不是 7 天前
        week_start = today_start - timedelta(days=6)

        online_count = len(await OnlineService.get_online_list(redis, db=db))

        users_sql = select(func.count()).select_from(UserModel).where(UserModel.is_deleted.is_(False))
        user_count = (await db.execute(users_sql)).scalar() or 0

        users_week_sql = (
            select(func.count()).select_from(UserModel)
            .where(UserModel.is_deleted.is_(False), UserModel.created_time >= week_start)
        )
        user_week_count = (await db.execute(users_week_sql)).scalar() or 0

        today_login_sql = (
            select(func.count()).select_from(LoginLogModel)
            .where(LoginLogModel.created_time >= today_start)
        )
        today_login_count = (await db.execute(today_login_sql)).scalar() or 0

        today_unique_sql = (
            select(func.count(func.distinct(LoginLogModel.username)))
            .select_from(LoginLogModel)
            .where(LoginLogModel.created_time >= today_start)
        )
        today_unique_count = (await db.execute(today_unique_sql)).scalar() or 0

        recent_stmt = (
            select(LoginLogModel.username, LoginLogModel.status, LoginLogModel.created_time,
                   LoginLogModel.login_ip, LoginLogModel.login_location)
            .where(LoginLogModel.is_deleted.is_(False))
            .order_by(LoginLogModel.created_time.desc())
            .limit(10)
        )
        recent_rows = (await db.execute(recent_stmt)).all()
        recent_logins = [
            RecentLoginItem(username=r.username, status=r.status, login_time=r.created_time,
                            login_ip=r.login_ip, login_location=r.login_location)
            for r in recent_rows
        ]

        # 近 7 天登录趋势：按天聚合登录次数 / 独立用户 / 新增用户（含今天，共 7 天）
        login_trend = await OnlineService._build_login_trend(db, today_start=today_start, week_start=week_start)

        result = DashboardStatsSchema(
            online_users=online_count,
            total_users=user_count,
            today_login_count=today_login_count,
            today_unique_users=today_unique_count,
            week_user_created=user_week_count,
            login_trend=login_trend,
            recent_logins=recent_logins,
        )
        return result

    @staticmethod
    async def _build_login_trend(db: AsyncSession, *, today_start: datetime, week_start: datetime) -> list[LoginTrendItem]:
        """构建近 7 天登录趋势（含今天，共 7 天，按日期倒序填充缺口为 0）。

        参数:
        - db (AsyncSession): 数据库会话
        - today_start (datetime): 今天零点
        - week_start (datetime): 7 天前零点

        返回:
        - list[LoginTrendItem]: 按日期升序的 7 天趋势
        """
        # 查询 7 天内每天登录次数与独立用户数
        login_sql = (
            select(
                func.date(LoginLogModel.created_time).label("day"),
                func.count().label("logins"),
                func.count(func.distinct(LoginLogModel.username)).label("unique_users"),
            )
            .where(
                LoginLogModel.is_deleted.is_(False),
                LoginLogModel.status == 1,  # 仅统计成功登录
                LoginLogModel.created_time >= week_start,
            )
            .group_by(func.date(LoginLogModel.created_time))
        )
        login_rows = (await db.execute(login_sql)).all()
        login_map = {str(r.day): (r.logins, r.unique_users) for r in login_rows}

        # 查询 7 天内每天新增用户数
        new_user_sql = (
            select(
                func.date(UserModel.created_time).label("day"),
                func.count().label("new_users"),
            )
            .where(
                UserModel.is_deleted.is_(False),
                UserModel.created_time >= week_start,
            )
            .group_by(func.date(UserModel.created_time))
        )
        new_rows = (await db.execute(new_user_sql)).all()
        new_map = {str(r.day): r.new_users for r in new_rows}

        # 生成连续 7 天日期序列（升序），缺口补 0
        trend: list[LoginTrendItem] = []
        for offset in range(7):
            d = week_start.date() + timedelta(days=offset)
            day_str = d.isoformat()
            logins, unique_users = login_map.get(day_str, (0, 0))
            trend.append(
                LoginTrendItem(
                    day=day_str,
                    logins=int(logins or 0),
                    unique_users=int(unique_users or 0),
                    new_users=int(new_map.get(day_str, 0) or 0),
                )
            )
        return trend
