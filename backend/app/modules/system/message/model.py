from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import ModelMixin


class MessageModel(ModelMixin):
    """站内消息表：一条消息属于一个收件人，已读状态也按收件人独立保存。"""

    __tablename__: str = "sys_message"
    __table_args__ = (
        UniqueConstraint("user_id", "dedupe_key", name="uq_sys_message_user_dedupe"),
        Index("ix_sys_message_user_read", "user_id", "is_read", "is_deleted"),
        Index("ix_sys_message_user_created", "user_id", "created_time"),
        {"comment": "站内消息表"},
    )

    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("sys_user.id", ondelete="CASCADE"),
        nullable=False,
        comment="收件人ID",
    )
    title: Mapped[str] = mapped_column(String(128), nullable=False, comment="消息标题")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="消息内容")
    message_type: Mapped[str] = mapped_column(String(32), nullable=False, default="system", comment="消息类型")
    biz_type: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="业务类型")
    biz_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="业务ID")
    link: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="点击跳转地址")
    is_read: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, comment="是否已读")
    read_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="已读时间")
    dedupe_key: Mapped[str | None] = mapped_column(String(191), nullable=True, comment="幂等键（同一收件人内唯一）")
