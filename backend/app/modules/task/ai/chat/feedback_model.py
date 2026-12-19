"""AI 对话回答反馈模型。

一条记录对应某位用户对某条 AI 回答的 👍/👎 评价；踩（down）可附补充说明，
可一键回灌为 Agno Eval Suite 的用例并保存评测记录。
"""

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import ModelMixin


class AiChatFeedbackModel(ModelMixin):
    """AI 对话回答反馈。"""

    __tablename__: str = "ai_chat_feedback"
    __table_args__: dict[str, str] = {"comment": "AI对话回答反馈"}

    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="反馈用户ID")
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="会话ID")
    message_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="消息ID")
    question: Mapped[str] = mapped_column(Text, nullable=False, comment="用户问题")
    answer: Mapped[str] = mapped_column(Text, nullable=False, comment="助手回答")
    rating: Mapped[str] = mapped_column(String(8), nullable=False, comment="评价(up:赞 down:踩)")
    comment: Mapped[str] = mapped_column(String(1000), default="", nullable=False, comment="补充说明")
    eval_record_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="最近一次反馈评测记录ID")
