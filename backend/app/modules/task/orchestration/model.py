from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, ModelMixin


class OrchestrationModel(ModelMixin):
    """任务编排定义：画布节点/边 + 最近一次运行状态。"""

    __tablename__: str = "task_orchestration"
    __table_args__: dict[str, str] = {"comment": "任务编排定义表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="编排名称")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="编排说明")
    graph: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, comment="画布节点与边")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:启用 1:停用)")
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="最近运行时间")
    last_run_status: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="最近运行状态")
    last_run_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="最近运行记录ID")
    rev: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="乐观锁")


class OrchestrationRunModel(ModelMixin):
    """任务编排执行记录。"""

    __tablename__: str = "task_orchestration_run"
    __table_args__: dict[str, str] = {"comment": "任务编排执行记录表"}

    orchestration_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="编排ID")
    orchestration_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="编排名称快照")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running", comment="running/success/failed")
    node_results: Mapped[list] = mapped_column(JSONType, nullable=False, default=list, comment="节点执行结果")
    logs: Mapped[list] = mapped_column(JSONType, nullable=False, default=list, comment="运行日志")
    error: Mapped[str | None] = mapped_column(Text, nullable=True, comment="失败原因")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="开始时间")
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="结束时间")
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="耗时毫秒")
    dbos_workflow_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True, comment="DBOS workflow ID")


class OrchestrationApprovalModel(ModelMixin):
    """人工审批决定记录。"""

    __tablename__: str = "task_orchestration_approval"
    __table_args__: dict[str, str] = {"comment": "任务编排人工审批记录表"}

    orchestration_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="编排ID")
    orchestration_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="编排名称快照")
    run_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="运行记录ID")
    dbos_workflow_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="DBOS workflow ID")
    node_id: Mapped[str] = mapped_column(String(64), nullable=False, comment="审批节点ID")
    node_label: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="审批节点名称")
    approved: Mapped[bool] = mapped_column(Boolean, nullable=False, comment="是否通过")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="审批意见")
    operator_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="审批人ID")
    operator_name: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="审批人名称")
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC), comment="审批时间")
