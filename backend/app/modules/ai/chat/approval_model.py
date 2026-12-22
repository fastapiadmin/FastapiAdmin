"""AI 工具审批持久化索引（Agno run 仍是状态源）。"""

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, ModelMixin


class AiToolApprovalModel(ModelMixin):
    __tablename__: str = "ai_tool_approval"
    __table_args__: dict[str, str] = {"comment": "AI工具审批索引"}

    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    agno_run_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    session_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    arguments: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    requirements: Mapped[list | None] = mapped_column(JSONType, nullable=True)
    model_config: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="暂停时模型配置")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ticket_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="AI 待确认工单 ID")
