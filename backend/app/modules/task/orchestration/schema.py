from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.base_schema import BaseQueryParam, BaseSchema

NodeType = Literal["start", "handler", "condition", "approval", "end"]
ConditionOperator = Literal["eq", "ne", "gt", "gte", "lt", "lte", "contains"]


class PositionSchema(BaseModel):
    x: float = 0
    y: float = 0


class ConditionSchema(BaseModel):
    field: str = Field(..., min_length=1, max_length=120, description="从上游结果读取的字段路径，如 status / data.id")
    operator: ConditionOperator = "eq"
    value: Any = None

    @field_validator("field")
    @classmethod
    def _strip_field(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("判断字段不能为空")
        return text


class NodeDataSchema(BaseModel):
    model_config = ConfigDict(extra="ignore")

    label: str = Field(default="未命名节点", max_length=64)
    handler: str | None = Field(default=None, max_length=120, description="内置处理器 key")
    params: dict[str, Any] = Field(default_factory=dict)
    condition: ConditionSchema | None = None
    description: str | None = Field(default=None, max_length=500)


class GraphNodeSchema(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    type: NodeType
    position: PositionSchema = Field(default_factory=PositionSchema)
    data: NodeDataSchema = Field(default_factory=NodeDataSchema)

    @field_validator("id")
    @classmethod
    def _valid_id(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("节点 ID 不能为空")
        return text


class GraphEdgeSchema(BaseModel):
    id: str = Field(..., min_length=1, max_length=64)
    source: str = Field(..., min_length=1, max_length=64)
    target: str = Field(..., min_length=1, max_length=64)
    sourceHandle: str | None = Field(default=None, description="条件节点的 true/false 出口")
    label: str | None = None


class GraphSchema(BaseModel):
    nodes: list[GraphNodeSchema] = Field(default_factory=list)
    edges: list[GraphEdgeSchema] = Field(default_factory=list)


class OrchestrationCreateSchema(BaseModel):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    graph: GraphSchema = Field(default_factory=GraphSchema)
    status: int = Field(default=0, ge=0, le=1)

    @field_validator("name")
    @classmethod
    def _strip_name(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("编排名称不能为空")
        return text


class OrchestrationUpdateSchema(OrchestrationCreateSchema):
    rev: int | None = Field(default=None, ge=0, description="乐观锁版本")


class OrchestrationQueryParam(BaseQueryParam):
    name: str | None = Field(default=None, description="编排名称", json_schema_extra={"q": "like"})
    status: int | None = Field(default=None, ge=0, le=1)


class OrchestrationListItemSchema(BaseSchema):
    name: str
    description: str | None = None
    status: int = 0
    node_count: int = 0
    edge_count: int = 0
    last_run_at: Any = None
    last_run_status: str | None = None
    rev: int = 0


class OrchestrationDetailSchema(OrchestrationListItemSchema):
    graph: GraphSchema


class RunNodeResultSchema(BaseModel):
    id: str
    label: str
    type: NodeType
    status: str
    output: Any = None
    error: str | None = None
    duration_ms: int = 0


class DBOSWorkflowStepSchema(BaseModel):
    function_id: int | None = None
    function_name: str | None = None
    output: Any = None
    error: str | None = None
    child_workflow_id: str | None = None
    started_at_epoch_ms: int | None = None
    completed_at_epoch_ms: int | None = None


class DBOSWorkflowStatusSchema(BaseModel):
    workflow_id: str
    status: str
    name: str | None = None
    queue_name: str | None = None
    app_version: str | None = None
    created_at_epoch_ms: int | None = None
    updated_at_epoch_ms: int | None = None
    completed_at_epoch_ms: int | None = None
    error: str | None = None
    steps: list[DBOSWorkflowStepSchema] = Field(default_factory=list)


class ApprovalRequestSchema(BaseModel):
    node_id: str
    label: str | None = None
    description: str | None = None
    timeout_seconds: int | None = None


class OrchestrationStartSchema(BaseModel):
    run_id: int
    orchestration_id: int
    dbos_workflow_id: str
    status: str = "running"


class OrchestrationRunStatusSchema(BaseModel):
    run_id: int
    orchestration_id: int
    status: str
    duration_ms: int | None = None
    dbos_workflow_id: str | None = None
    nodes: list[RunNodeResultSchema] = Field(default_factory=list)
    logs: list[str] = Field(default_factory=list)
    error: str | None = None
    started_at: Any = None
    ended_at: Any = None
    pending_approval: ApprovalRequestSchema | None = None


class PendingApprovalSchema(BaseModel):
    run_id: int
    orchestration_id: int
    orchestration_name: str
    dbos_workflow_id: str
    started_at: Any = None
    node_id: str
    label: str | None = None
    description: str | None = None
    timeout_seconds: int | None = None


class OrchestrationApprovalRecordSchema(BaseSchema):
    id: int
    orchestration_id: int | None = None
    orchestration_name: str | None = None
    run_id: int | None = None
    dbos_workflow_id: str
    node_id: str
    node_label: str | None = None
    approved: bool
    comment: str | None = None
    operator_id: int | None = None
    operator_name: str | None = None
    decided_at: Any = None


class ApprovalSignalSchema(BaseModel):
    node_id: str = Field(..., min_length=1, max_length=64)
    approved: bool
    comment: str | None = Field(default=None, max_length=500)


class OrchestrationRunResultSchema(BaseModel):
    run_id: int
    orchestration_id: int
    status: str
    duration_ms: int
    dbos_workflow_id: str | None = None
    nodes: list[RunNodeResultSchema]
    logs: list[str]
    error: str | None = None
    started_at: Any = None
    ended_at: Any = None


class OrchestrationRunRecordSchema(BaseSchema):
    orchestration_id: int
    orchestration_name: str
    status: str
    node_results: list = Field(default_factory=list)
    logs: list = Field(default_factory=list)
    error: str | None = None
    duration_ms: int | None = None
    dbos_workflow_id: str | None = None
    started_at: Any = None
    ended_at: Any = None
