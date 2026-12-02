"""当前用户登录身份绑定：OAuth + 手机号。"""

from __future__ import annotations

from datetime import datetime

from redis.asyncio.client import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema
from app.core.exceptions import CustomException
from app.modules.system.user.model import UserModel, UserSocialModel

from .sms_service import SmsService


class IdentityService:
    """登录身份是用户的可绑定凭证，不能把身份挂到多个用户。"""

    @staticmethod
    async def list_identities(auth: AuthSchema, db: AsyncSession) -> list[dict]:
        rows = (
            await db.execute(
                select(UserSocialModel)
                .where(UserSocialModel.user_id == auth.user.id, UserSocialModel.is_deleted.is_(False))
                .order_by(UserSocialModel.id.asc())
            )
        ).scalars().all()
        return [
            {
                "id": row.id,
                "provider": row.platform,
                "provider_user_id": row.open_id,
                "display_name": row.nickname or "",
                "created_time": row.created_time,
            }
            for row in rows
        ]

    @staticmethod
    async def find_identity(db: AsyncSession, provider: str, provider_user_id: str) -> UserSocialModel | None:
        return (
            await db.execute(
                select(UserSocialModel).where(
                    UserSocialModel.platform == provider,
                    UserSocialModel.open_id == provider_user_id,
                )
            )
        ).scalars().first()

    @staticmethod
    async def bind_identity(
        db: AsyncSession,
        *,
        user_id: int,
        provider: str,
        provider_user_id: str,
        union_id: str | None = None,
        nickname: str | None = None,
        avatar: str | None = None,
    ) -> UserSocialModel:
        if not user_id:
            raise CustomException(msg="绑定用户不存在")
        existing = await IdentityService.find_identity(db, provider, provider_user_id)
        if existing and existing.user_id != user_id:
            raise CustomException(msg="该账号已绑定其他系统用户，请先解绑")
        if existing:
            existing.is_deleted = False
            existing.deleted_time = None
            existing.union_id = union_id or existing.union_id
            existing.nickname = nickname or existing.nickname
            existing.avatar = avatar or existing.avatar
            await db.flush()
            return existing
        binding = UserSocialModel(
            user_id=user_id,
            platform=provider,
            open_id=provider_user_id,
            union_id=union_id,
            nickname=nickname,
            avatar=avatar,
        )
        db.add(binding)
        await db.flush()
        return binding

    @staticmethod
    async def unbind_identity(auth: AuthSchema, db: AsyncSession, identity_id: int) -> None:
        row = (
            await db.execute(
                select(UserSocialModel).where(
                    UserSocialModel.id == identity_id,
                    UserSocialModel.user_id == auth.user.id,
                    UserSocialModel.is_deleted.is_(False),
                )
            )
        ).scalars().first()
        if not row:
            raise CustomException(msg="绑定身份不存在")
        row.is_deleted = True
        row.deleted_time = datetime.now()
        await db.flush()

    @staticmethod
    async def send_phone_bind_code(auth: AuthSchema, db: AsyncSession, redis: Redis, phone: str) -> None:
        await IdentityService._ensure_phone_available(auth, db, phone)
        await SmsService.send_code(redis, phone, None)

    @staticmethod
    async def bind_phone(auth: AuthSchema, db: AsyncSession, redis: Redis, phone: str, code: str) -> None:
        await IdentityService._ensure_phone_available(auth, db, phone)
        await SmsService.verify_code(redis, phone, code)
        user = await db.get(UserModel, auth.user.id)
        if not user:
            raise CustomException(msg="用户不存在")
        user.mobile = phone
        await IdentityService.bind_identity(
            db,
            user_id=user.id,
            provider="phone",
            provider_user_id=phone,
            nickname=f"手机号 {phone[-4:]}",
        )
        await db.flush()

    @staticmethod
    async def _ensure_phone_available(auth: AuthSchema, db: AsyncSession, phone: str) -> None:
        conflict = (
            await db.execute(
                select(UserModel).where(
                    UserModel.mobile == phone,
                    UserModel.id != auth.user.id,
                    UserModel.is_deleted.is_(False),
                )
            )
        ).scalars().first()
        if conflict:
            raise CustomException(msg="该手机号已绑定其他账号")
        binding = await IdentityService.find_identity(db, "phone", phone)
        if binding and not binding.is_deleted and binding.user_id != auth.user.id:
            raise CustomException(msg="该手机号已绑定其他账号")
