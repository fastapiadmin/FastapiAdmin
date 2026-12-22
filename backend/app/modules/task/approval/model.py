from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, ModelMixin


class ApprovalRequestModel(ModelMixin):
    """审批申请单。"""

    __tablename__: str = "task_approval_request"
    __table_args__: dict[str, str] = {"comment": "审批申请单"}

    template_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True, comment="模板编码")
    title: Mapped[str] = mapped_column(String(128), nullable=False, comment="申请标题")
    applicant_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="申请人ID")
    applicant_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="申请人名称")
    dept_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="申请人部门ID")
    payload: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, comment="表单数据")
    summary: Mapped[str] = mapped_column(String(512), nullable=False, default="", comment="列表摘要")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True, comment="申请状态")
    current_step: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment="当前审批步骤")
    total_steps: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment="审批步骤总数")
    result: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="执行结果或失败信息")
    finished_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="完成时间")


class ApprovalStepModel(ModelMixin):
    """审批步骤及提交时的候选审批人快照。"""

    __tablename__: str = "task_approval_step"
    __table_args__ = (
        UniqueConstraint("request_id", "step_no", name="uq_task_approval_step_request_step"),
        {"comment": "审批步骤"},
    )

    request_id: Mapped[int] = mapped_column(
        ForeignKey("task_approval_request.id", ondelete="CASCADE"), nullable=False, index=True, comment="申请单ID"
    )
    step_no: Mapped[int] = mapped_column(Integer, nullable=False, comment="步骤序号")
    title: Mapped[str] = mapped_column(String(64), nullable=False, comment="步骤名称")
    candidate_ids: Mapped[list] = mapped_column(JSONType, nullable=False, default=list, comment="候选审批人ID")
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", comment="步骤状态")
    handler_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="实际处理人ID")
    handler_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="实际处理人名称")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="审批意见")
    handled_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="处理时间")


class ApprovalEventModel(ModelMixin):
    """审批申请的时间线事件。"""

    __tablename__: str = "task_approval_event"
    __table_args__: dict[str, str] = {"comment": "审批申请事件"}

    request_id: Mapped[int] = mapped_column(
        ForeignKey("task_approval_request.id", ondelete="CASCADE"), nullable=False, index=True, comment="申请单ID"
    )
    event: Mapped[str] = mapped_column(String(32), nullable=False, comment="事件类型")
    operator_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="操作人ID")
    operator_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="操作人名称")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="意见或说明")
