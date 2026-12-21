"""知识库评测记录模型。"""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, ModelMixin


class AiEvalRecordModel(ModelMixin):
    """一次知识库检索/回答评测的结果快照。"""

    __tablename__: str = "ai_eval_record"
    __table_args__: dict[str, str] = {"comment": "AI知识库评测记录"}

    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态")
    name: Mapped[str] = mapped_column(String(200), nullable=False, comment="评测名称")
    eval_type: Mapped[str] = mapped_column(String(20), nullable=False, index=True, comment="评测类型(retrieval/answer)")
    cases: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="评测输入")
    result: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="评测结果")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="发起用户ID")
