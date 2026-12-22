"""AI 任务结果与附件持久化模型。"""

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import ModelMixin, UserMixin


class AiTaskArtifactModel(ModelMixin, UserMixin):
    """任务结果或附件记录。"""

    __tablename__: str = "ai_task_artifact"
    __table_args__: dict[str, str] = {"comment": "AI任务结果与附件表"}

    task_type: Mapped[str] = mapped_column(String(16), nullable=False, index=True, comment="chat/workflow")
    task_id: Mapped[str] = mapped_column(String(100), nullable=False, index=True, comment="会话ID或工作流运行ID")
    task_title: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="任务标题")
    name: Mapped[str] = mapped_column(String(200), nullable=False, comment="产物名称")
    kind: Mapped[str] = mapped_column(String(16), nullable=False, default="result", index=True, comment="result/attachment")
    format: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="markdown/json/text/文件扩展名")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="结果正文")
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="附件服务端路径")
    file_url: Mapped[str | None] = mapped_column(String(1000), nullable=True, comment="附件访问地址")
    file_name: Mapped[str | None] = mapped_column(String(255), nullable=True, comment="附件安全文件名")
    file_size: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="附件大小(字节)")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active", comment="状态")
