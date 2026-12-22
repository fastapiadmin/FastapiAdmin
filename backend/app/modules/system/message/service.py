from collections.abc import Iterable
from datetime import UTC, datetime

from sqlalchemy import String, case, cast, func, literal, null, select, text, union_all, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.logger import logger
from app.modules.system.notice.model import NoticeModel, NoticeReadModel
from app.modules.system.notice.service import NoticeService

from .model import MessageModel
from .schema import MessageFeedItemSchema, MessageFeedTypeCountSchema, MessageOutSchema, MessageQueryParam
from .stream import message_stream_manager


async def _push_unread_changed(user_id: int, unread: int, *, created: bool = False) -> None:
    """推送轻量未读变化信号；推送失败不影响消息写入。

    ``created`` 仅用于创建新消息后的推送，前端据此提示新消息；
    阅读状态变化只更新未读数，不应触发提示音。
    """
    payload: dict[str, int | bool] = {"unread": unread}
    if created:
        payload["created"] = True
    try:
        await message_stream_manager.send_to_user(user_id, {"type": "message_update", "data": payload})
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

    async def feed_page(
        self,
        page_no: int,
        page_size: int,
        search: MessageQueryParam | None = None,
    ) -> PageResultSchema[MessageFeedItemSchema]:
        """统一消息中心：站内消息 + 已发布公告/通知，按时间倒序。"""
        feed = self._feed_select()

        conditions = []
        if search is not None:
            if search.is_read is not None:
                conditions.append(feed.c.is_read.is_(search.is_read))
            if search.message_type:
                conditions.append(feed.c.message_type == search.message_type)

        total = (
            await self.db.scalar(select(func.count()).select_from(feed).where(*conditions))
        ) or 0
        rows = (
            await self.db.execute(
                select(feed)
                .where(*conditions)
                .order_by(feed.c.created_time.desc(), feed.c.source.asc(), feed.c.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).mappings().all()
        items = [
            MessageFeedItemSchema(
                key=f"{row['source']}:{row['id']}",
                source=row["source"],
                id=row["id"],
                title=row["title"],
                content=row["content"],
                message_type=row["message_type"],
                is_read=row["is_read"],
                read_time=row["read_time"],
                link=row["link"],
                created_time=row["created_time"],
            )
            for row in rows
        ]
        return PageResultSchema[MessageFeedItemSchema](
            page_no=page_no,
            page_size=page_size,
            total=total,
            has_next=page_no * page_size < total,
            items=items,
        )

    def _feed_select(self):
        """构造站内消息 + 已发布公告/通知的统一子查询。"""
        message_stmt = select(
            MessageModel.id.label("id"),
            literal("message").label("source"),
            MessageModel.title.label("title"),
            MessageModel.content.label("content"),
            MessageModel.message_type.label("message_type"),
            MessageModel.is_read.label("is_read"),
            MessageModel.read_time.label("read_time"),
            MessageModel.link.label("link"),
            MessageModel.created_time.label("created_time"),
        ).where(MessageModel.user_id == self.user_id, MessageModel.is_deleted.is_(False))

        notice_stmt = (
            select(
                NoticeModel.id.label("id"),
                literal("notice").label("source"),
                NoticeModel.notice_title.label("title"),
                NoticeModel.notice_content.label("content"),
                case((NoticeModel.notice_type == "2", "announcement"), else_="notice").label("message_type"),
                case((NoticeReadModel.id.is_not(None), True), else_=False).label("is_read"),
                NoticeReadModel.read_at.label("read_time"),
                cast(null(), String(255)).label("link"),
                NoticeModel.created_time.label("created_time"),
            )
            .select_from(NoticeModel)
            .outerjoin(
                NoticeReadModel,
                (NoticeReadModel.notice_id == NoticeModel.id)
                & (NoticeReadModel.user_id == self.user_id),
            )
            .where(NoticeModel.status == 1, NoticeModel.is_deleted.is_(False))
        )
        return union_all(message_stmt, notice_stmt).subquery("message_feed")

    async def feed_type_counts(self) -> list[MessageFeedTypeCountSchema]:
        """统一消息中心各类型的总数与未读数（公告/通知合并进各自类型）。"""
        feed = self._feed_select()
        rows = (
            await self.db.execute(
                select(
                    feed.c.message_type,
                    func.count().label("total"),
                    func.sum(case((feed.c.is_read.is_(False), 1), else_=0)).label("unread"),
                )
                .select_from(feed)
                .group_by(feed.c.message_type)
                .order_by(feed.c.message_type.asc())
            )
        ).mappings().all()
        return [
            MessageFeedTypeCountSchema(
                message_type=row["message_type"],
                total=int(row["total"] or 0),
                unread=int(row["unread"] or 0),
            )
            for row in rows
        ]

    async def feed_unread_count(self) -> int:
        """统一消息中心未读数：站内消息 + 已发布公告/通知。"""
        notice_unread = await NoticeService(self.auth, self.db).unread_count(self.user_id)
        return await self.unread_count() + notice_unread

    async def feed_mark_read(
        self,
        message_ids: list[int] | None = None,
        notice_ids: list[int] | None = None,
    ) -> int:
        """按来源标记统一消息中心已读；都缺省时全部标记。"""
        if message_ids is None and notice_ids is None:
            await self.mark_read(None)
            await NoticeService(self.auth, self.db).mark_read(self.user_id, None)
        else:
            if message_ids is not None:
                await self.mark_read(message_ids)
            if notice_ids is not None:
                await NoticeService(self.auth, self.db).mark_read(self.user_id, notice_ids)
        unread = await self.feed_unread_count()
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
            await _push_unread_changed(user_id, unread, created=True)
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
