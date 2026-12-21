from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import func, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.logger import logger

from .model import MessageModel
from .schema import MessageOutSchema, MessageQueryParam
from .stream import message_stream_manager


async def _push_unread_changed(user_id: int, unread: int) -> None:
    """推送轻量未读变化信号；推送失败不影响消息写入。"""
    try:
        await message_stream_manager.send_to_user(user_id, {"type": "message_update", "data": {"unread": unread}})
    except Exception as e:
        logger.warning("站内消息实时推送失败（不影响业务）: {}", e)


class MessageService:
    """站内消息服务（按当前登录用户隔离）。"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    @property
    def user_id(self) -> int:
        return int(self.auth.user.id)

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: MessageQueryParam | None = None,
    ) -> PageResultSchema[MessageOutSchema]:
        """分页查询当前用户的消息（最新在前）。"""
        conditions = [MessageModel.user_id == self.user_id, MessageModel.is_deleted.is_(False)]
        if search is not None:
            if search.is_read is not None:
                conditions.append(MessageModel.is_read.is_(search.is_read))
            if search.message_type:
                conditions.append(MessageModel.message_type == search.message_type)

        total = await self.db.scalar(select(func.count()).select_from(MessageModel).where(*conditions)) or 0
        rows = (
            await self.db.scalars(
                select(MessageModel)
                .where(*conditions)
                .order_by(MessageModel.created_time.desc(), MessageModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        items = [MessageOutSchema.model_validate(row) for row in rows]
        return PageResultSchema[MessageOutSchema](
            page_no=page_no,
            page_size=page_size,
            total=total,
            has_next=page_no * page_size < total,
            items=items,
        )

    async def unread_count(self) -> int:
        """当前用户的未读消息数。"""
        return await self.unread_count_for(self.db, self.user_id)

    @staticmethod
    async def unread_count_for(db: AsyncSession, user_id: int) -> int:
        count = await db.scalar(
            select(func.count())
            .select_from(MessageModel)
            .where(
                MessageModel.user_id == user_id,
                MessageModel.is_deleted.is_(False),
                MessageModel.is_read.is_(False),
            )
        )
        return int(count or 0)

    async def mark_read(self, message_ids: list[int] | None = None) -> int:
        """标记消息已读；缺省把当前用户的全部未读消息标为已读。"""
        conditions = [
            MessageModel.user_id == self.user_id,
            MessageModel.is_deleted.is_(False),
            MessageModel.is_read.is_(False),
        ]
        if message_ids is not None:
            if not message_ids:
                return await self.unread_count()
            conditions.append(MessageModel.id.in_(message_ids))

        await self.db.execute(
            update(MessageModel)
            .where(*conditions)
            .values(is_read=True, read_time=datetime.now(UTC))
        )
        await self.db.flush()
        unread = await self.unread_count()
        await _push_unread_changed(self.user_id, unread)
        return unread

    @staticmethod
    async def create_messages(
        db: AsyncSession,
        user_ids: Iterable[int],
        *,
        title: str,
        content: str | None = None,
        message_type: str = "system",
        biz_type: str | None = None,
        biz_id: str | None = None,
        link: str | None = None,
        dedupe_key: str | None = None,
    ) -> int:
        """给一组收件人创建站内消息并推送未读变化信号（系统事件入口）。

        `dedupe_key` 在同一收件人内幂等；重复事件不再插入。
        """
        recipients = sorted({int(user_id) for user_id in user_ids if user_id is not None})
        if not recipients:
            return 0

        if dedupe_key:
            existing = set(
                (
                    await db.scalars(
                        select(MessageModel.user_id).where(
                            MessageModel.user_id.in_(recipients),
                            MessageModel.dedupe_key == dedupe_key,
                        )
                    )
                ).all()
            )
            recipients = [user_id for user_id in recipients if user_id not in existing]
            if not recipients:
                return 0

        db.add_all(
            [
                MessageModel(
                    user_id=user_id,
                    title=title,
                    content=content,
                    message_type=message_type,
                    biz_type=biz_type,
                    biz_id=biz_id,
                    link=link,
                    dedupe_key=dedupe_key,
                )
                for user_id in recipients
            ]
        )
        await db.flush()

        for user_id in recipients:
            unread = await MessageService.unread_count_for(db, user_id)
            await _push_unread_changed(user_id, unread)
        return len(recipients)

    @staticmethod
    async def permission_recipient_ids(db: AsyncSession, permission: str) -> list[int]:
        """返回拥有指定权限的启用用户 + 启用超管（流程审批通知收件人）。"""
        rows = await db.execute(
            text(
                """
                SELECT DISTINCT u.id
                FROM sys_user u
                LEFT JOIN sys_user_roles ur ON ur.user_id = u.id
                LEFT JOIN sys_role r
                  ON r.id = ur.role_id AND r.is_deleted = false AND r.status = 0
                LEFT JOIN sys_role_menus rm ON rm.role_id = r.id
                LEFT JOIN sys_menu m ON m.id = rm.menu_id AND m.is_deleted = false
                WHERE u.is_deleted = false AND u.status = 0
                  AND (u.is_superuser = true OR m.permission = :permission)
                """
            ),
            {"permission": permission},
        )
        return [int(user_id) for user_id in rows.scalars().all()]
