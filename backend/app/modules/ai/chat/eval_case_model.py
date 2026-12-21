"""知识库评测用例集模型。"""

from sqlalchemy import Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, ModelMixin


class AiEvalCaseSetModel(ModelMixin):
    """可重复运行的评测用例集。"""

    __tablename__: str = "ai_eval_case_set"
    __table_args__: dict[str, str] = {"comment": "AI知识库评测用例集"}

    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态")
    name: Mapped[str] = mapped_column(String(200), nullable=False, comment="用例集名称")
    cases: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="用例列表")
    user_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="创建用户ID")
