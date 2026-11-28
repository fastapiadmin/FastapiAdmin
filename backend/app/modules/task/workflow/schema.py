from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.base_schema import BaseQueryParam, BaseSchema

from .definition import WorkflowDefinition


class StarterScope(BaseModel):
    scope: Literal["all", "roles", "users"] = "all"
    role_ids: list[int] = Field(default_factory=list)
    user_ids: list[int] = Field(default_factory=list)


class WorkflowCreateSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, max_length=32)
    starter_scope: StarterScope | None = None
    owner_id: int | None = None


class WorkflowUpdateSchema(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, max_length=32)
    starter_scope: StarterScope | None = None
    owner_id: int | None = None
    rev: int | None = None


class WorkflowQueryParam(BaseQueryParam):
    name: str | None = Field(None, description="流程名称", json_schema_extra={"q": "like"})
    status: int | None = Field(None, ge=0, le=1, json_schema_extra={"q": "eq"})
    category: str | None = Field(None, max_length=32, json_schema_extra={"q": "eq"})


class VersionSummarySchema(BaseModel):
    id: int
    version: int | None = None
    status: str
    checksum: str = ""
    change_note: str | None = None
    published_at: datetime | None = None
    rev: int = 0
    updated_time: datetime | None = None


class VersionOutSchema(VersionSummarySchema):
    workflow_id: int
    definition: dict[str, Any]
    layout: dict[str, Any] | None = None


class WorkflowListItemSchema(BaseModel):
    id: int
    name: str
    description: str | None = None
    status: int
    key: str | None = None
    category: str | None = None
    starter_scope: dict[str, Any] | None = None
    current_version_id: int | None = None
    current_version: VersionSummarySchema | None = None
    draft_version: VersionSummarySchema | None = None
    instance_count_30d: int = 0
    approved_count_30d: int = 0
    created_time: datetime | None = None
    updated_time: datetime | None = None
    rev: int = 0


class WorkflowDetailSchema(WorkflowListItemSchema):
    current_definition: dict[str, Any] | None = None
    draft_definition: dict[str, Any] | None = None
    draft_layout: dict[str, Any] | None = None


class DraftSaveSchema(BaseModel):
    definition: WorkflowDefinition
    layout: dict[str, Any] | None = None
    rev: int = 0


class PublishSchema(BaseModel):
    version_id: int
    change_note: str = Field(..., min_length=1, max_length=200)
    draft_rev: int | None = None


class ValidateSchema(BaseModel):
    definition: WorkflowDefinition


class DefinitionIssueSchema(BaseModel):
    code: str
    level: Literal["error", "warning"] = "error"
    node_id: str | None = None
    field_key: str | None = None
    message: str
    fix_hint: str | None = None


class ValidateResultSchema(BaseModel):
    valid: bool
    issues: list[DefinitionIssueSchema] = Field(default_factory=list)


class PreviewSchema(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)


class StartSchema(BaseModel):
    data: dict[str, Any] = Field(default_factory=dict)
    request_id: str | None = Field(default=None, max_length=64)


class FormFieldSchema(BaseModel):
    key: str
    label: str
    type: str
    required: bool = False
    default: Any = None
    help: str | None = None
    placeholder: str | None = None
    options: list[dict[str, Any]] | None = None
    min_value: str | None = None
    max_value: str | None = None
    max_length: int | None = None
    scale: int | None = None
    multiple: bool | None = None
    max_count: int | None = None
    max_size_mb: int | None = None
    width: str | None = None


class FormSchemaOut(BaseModel):
    workflow_id: int
    name: str
    key: str | None = None
    version: int | None = None
    fields: list[FormFieldSchema] = Field(default_factory=list)


class InstanceQueryParam(BaseQueryParam):
    mine: Literal["created", "involved", "all"] = Field(default="involved", description="我的发起/我参与/全部")
    workflow_id: int | None = Field(default=None, ge=1)
    status: str | None = Field(default=None, description="running/failed/completed/rejected/cancelled")
    created_id: int | None = Field(default=None, ge=1)
    assignee_id: int | None = Field(default=None, ge=1)
    overdue: bool | None = None
    failed: bool | None = None
    stuck: bool | None = None


class InstanceListItemSchema(BaseModel):
    id: int
    workflow_id: int
    workflow_name: str
    version: int | None = None
    status: str
    result: str | None = None
    current_node_id: str | None = None
    current_node_name: str | None = None
    current_assignee_id: int | None = None
    current_assignee_name: str | None = None
    created_id: int | None = None
    created_name: str | None = None
    created_time: datetime | None = None
    updated_time: datetime | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    due_at: datetime | None = None
    error_code: str | None = None
    error_message: str | None = None


class EventOutSchema(BaseModel):
    id: int
    seq: int
    type: str
    node_id: str | None = None
    task_id: int | None = None
    actor_id: int | None = None
    actor_kind: str
    payload: dict[str, Any] = Field(default_factory=dict)
    created_time: datetime | None = None


class TaskOutSchema(BaseModel):
    id: int
    instance_id: int
    workflow_id: int | None = None
    workflow_name: str | None = None
    node_id: str | None = None
    node_name: str
    assignee_id: int | None = None
    assignee_name: str | None = None
    actor_id: int | None = None
    status: str
    comment: str | None = None
    attempt: int = 1
    task_kind: str = "approval"
    due_at: datetime | None = None
    acted_at: datetime | None = None
    created_time: datetime | None = None
    data: dict[str, Any] | None = None
    overdue: bool = False


class InstanceDetailSchema(InstanceListItemSchema):
    data: dict[str, Any] = Field(default_factory=dict)
    tasks: list[TaskOutSchema] = Field(default_factory=list)
    events: list[EventOutSchema] = Field(default_factory=list)
    definition: dict[str, Any] | None = None
    available_actions: list[str] = Field(default_factory=list)
    my_pending_task_id: int | None = None


class TaskActionSchema(BaseModel):
    comment: str | None = Field(default=None, max_length=500)


class TransferSchema(BaseModel):
    target_user_id: int = Field(..., ge=1)
    reason: str | None = Field(default=None, max_length=200)


class ReasonSchema(BaseModel):
    reason: str = Field(..., min_length=1, max_length=500)


class InstanceAbnormalSchema(BaseModel):
    overdue: int = 0
    failed: int = 0
    stuck: int = 0
    total: int = 0


class WorkflowOverviewSchema(BaseModel):
    """旧概览兼容：新前端使用各页面自己的统计。"""

    workflow_total: int = 0
    workflow_active: int = 0
    pending_tasks: int = 0
    instance_total: int = 0
    running_instances: int = 0
    completed_instances: int = 0


class WorkflowOutSchema(BaseSchema):
    """兼容旧端点的最小输出。"""

    model_config = ConfigDict(from_attributes=True)

    name: str | None = None
    description: str | None = None
    status: int = 0
    steps: list[dict] = Field(default_factory=list)
