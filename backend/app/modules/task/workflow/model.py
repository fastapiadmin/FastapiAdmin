from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, MappedBase, ModelMixin, UserMixin
from app.utils.common_util import uuid4_str


class WorkflowModel(ModelMixin, UserMixin):
    """流程定义聚合根。

    P0 语义：``current_version_id`` 指向当前已发布版本；``status`` 0=可发起，1=已下线/未发布。
    旧列 ``steps`` 仅作只读兼容，P1 删除。
    """

    __tablename__: str = "task_workflow"
    __table_args__: dict[str, str] = {"comment": "流程定义表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="流程名称")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="流程说明")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:可发起 1:已下线/未发布)")
    steps: Mapped[list] = mapped_column(JSONType, nullable=False, default=list, comment="旧版步骤（只读兼容）")
    key: Mapped[str | None] = mapped_column(String(64), nullable=True, unique=True, comment="稳定业务标识")
    category: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="分类")
    current_version_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="当前发布版本ID")
    starter_scope: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="发起范围")
    owner_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="流程负责人")
    rev: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="元信息乐观锁")


class WorkflowVersionModel(ModelMixin, UserMixin):
    """不可变流程版本；draft 可编辑，published/archived 只读。"""

    __tablename__: str = "task_workflow_version"
    __table_args__ = (
        UniqueConstraint("workflow_id", "version", name="uq_task_workflow_version_no"),
        Index("ix_task_workflow_version_status", "workflow_id", "status"),
        {"comment": "流程版本表"},
    )

    workflow_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="流程ID")
    version: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="版本号（草稿为空）")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft", comment="draft/published/archived")
    definition: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, comment="定义文档（不含布局）")
    layout: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="画布坐标/缩放")
    checksum: Mapped[str] = mapped_column(String(64), nullable=False, default="", comment="定义规范化校验和")
    change_note: Mapped[str | None] = mapped_column(String(200), nullable=True, comment="发布说明")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="发布时间")
    published_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="发布人")
    rev: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="草稿乐观锁")


class WorkflowInstanceModel(ModelMixin, UserMixin):
    """流程实例；P0 用稳定 current_node_id 推进，旧 current_index 仅兼容读取。"""

    __tablename__: str = "task_workflow_instance"
    __table_args__ = (
        UniqueConstraint("workflow_id", "created_id", "request_id", name="uq_task_workflow_instance_request"),
        Index("ix_task_workflow_instance_status_updated", "status", "updated_time"),
        Index("ix_task_workflow_instance_version", "version_id"),
        {"comment": "流程实例表"},
    )

    workflow_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="流程ID")
    workflow_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="流程名称快照")
    version_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="绑定的版本ID")
    version: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="版本号（冗余展示）")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running", comment="running/failed/completed/rejected/cancelled")
    result: Mapped[str | None] = mapped_column(String(16), nullable=True, comment="approved/rejected/withdrawn/cancelled")
    current_node_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="当前节点稳定ID")
    failed_node_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="失败节点ID")
    data: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, comment="表单数据")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="错误码")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="错误说明")
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True, comment="发起幂等键")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="开始时间")
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="结束时间")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="实例SLA")
    state_version: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态乐观锁")

    # 旧列：P0 兼容读取，P1 删除
    current_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="旧版步骤索引")
    steps: Mapped[list] = mapped_column(JSONType, nullable=False, default=list, comment="旧版步骤快照")
    context: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict, comment="旧版上下文")
    error: Mapped[str | None] = mapped_column(Text, nullable=True, comment="旧版错误文本")


class WorkflowTaskModel(ModelMixin, UserMixin):
    """审批任务；P0 用 node_id + attempt 唯一标识一次审批。"""

    __tablename__: str = "task_workflow_task"
    __table_args__ = (
        UniqueConstraint("instance_id", "node_id", "attempt", name="uq_task_workflow_task_node_attempt"),
        Index("ix_task_workflow_task_inbox", "assignee_id", "status", "created_time"),
        Index("ix_task_workflow_task_instance_status", "instance_id", "status"),
        Index("ix_task_workflow_task_due", "status", "due_at"),
        {"comment": "流程审批任务表"},
    )

    instance_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True, comment="实例ID")
    node_id: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="稳定节点ID")
    node_name: Mapped[str] = mapped_column(String(64), nullable=False, default="", comment="节点名称快照")
    attempt: Mapped[int] = mapped_column(Integer, default=1, nullable=False, comment="同节点重入序号")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending", comment="pending/approved/rejected/transferred/cancelled")
    assignee_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="当前处理人")
    assignee_name: Mapped[str | None] = mapped_column(String(32), nullable=True, comment="处理人快照")
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="实际操作人")
    comment: Mapped[str | None] = mapped_column(Text, nullable=True, comment="审批意见")
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="节点时限")
    overdue_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="超时通知时间")
    transfer_from_id: Mapped[int | None] = mapped_column(Integer, nullable=True, comment="转交来源任务")
    task_kind: Mapped[str] = mapped_column(String(16), default="approval", nullable=False, comment="approval/cc/add_sign")
    acted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, comment="处理时间")

    # 旧列：P0 兼容读取，P1 删除
    step_index: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment="旧版步骤索引")
    step_name: Mapped[str] = mapped_column(String(64), nullable=False, default="", comment="旧版步骤名称")


class WorkflowEventModel(MappedBase):
    """实例事件流（append-only）。

    刻意不使用 ModelMixin：事件没有软删/更新时间，只有追加。
    """

    __tablename__: str = "task_workflow_event"
    __table_args__ = (
        UniqueConstraint("instance_id", "seq", name="uq_task_workflow_event_seq"),
        Index("ix_task_workflow_event_instance", "instance_id", "id"),
        Index("ix_task_workflow_event_type_time", "type", "created_time"),
        {"comment": "流程实例事件表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    uuid: Mapped[str] = mapped_column(String(64), default=uuid4_str, nullable=False, unique=True)
    instance_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    type: Mapped[str] = mapped_column(String(40), nullable=False)
    node_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor_kind: Mapped[str] = mapped_column(String(8), nullable=False, default="user")
    payload: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    created_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )


class WorkflowAttachmentModel(MappedBase):
    """实例附件；独立表便于按参与人鉴权与清理。"""

    __tablename__: str = "task_workflow_attachment"
    __table_args__ = (
        Index("ix_task_workflow_attachment_instance", "instance_id"),
        Index("ix_task_workflow_attachment_field", "field_key"),
        {"comment": "流程实例附件表"},
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    uuid: Mapped[str] = mapped_column(String(64), default=uuid4_str, nullable=False, unique=True)
    instance_id: Mapped[int] = mapped_column(Integer, nullable=False)
    node_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    field_key: Mapped[str] = mapped_column(String(32), nullable=False)
    file_path: Mapped[str] = mapped_column(String(255), nullable=False)
    origin_name: Mapped[str] = mapped_column(String(255), nullable=False)
    size: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    uploader_id: Mapped[int] = mapped_column(Integer, nullable=False)
    created_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False
    )
