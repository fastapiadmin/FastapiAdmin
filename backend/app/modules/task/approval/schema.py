"""审批中心模板请求的字段校验模型。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.core.base_schema import BaseSchema
from app.core.validator import DateTimeStr


def _strip_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class PermissionChangePayload(BaseModel):
    """权限变更申请：给自己追加角色。"""

    role_ids: list[int] = Field(min_length=1, description="申请追加的角色ID")
    reason: str = Field(min_length=1, max_length=500, description="申请原因")

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: object) -> object:
        return _strip_text(value)

    @field_validator("role_ids")
    @classmethod
    def dedupe_role_ids(cls, value: list[int]) -> list[int]:
        return list(dict.fromkeys(value))


class SensitiveOperationPayload(BaseModel):
    """敏感操作申请：导出用户或强制下线。"""

    action_code: Literal["user_export", "force_offline"]
    reason: str = Field(min_length=1, max_length=500, description="申请原因")
    user_id: int | None = Field(default=None, ge=1, description="强制下线的目标用户ID")
    keyword: str | None = Field(default=None, max_length=100, description="导出用户时的名称关键字")
    dept_id: int | None = Field(default=None, ge=1, description="导出用户时的部门ID")
    status: int | None = Field(default=None, ge=0, le=1, description="导出用户时的状态筛选")

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: object) -> object:
        return _strip_text(value)

    @field_validator("keyword", mode="before")
    @classmethod
    def strip_keyword(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_force_offline_user(self) -> SensitiveOperationPayload:
        if self.action_code == "force_offline" and self.user_id is None:
            raise ValueError("强制下线必须填写目标用户ID")
        return self


class TaskPublishPayload(BaseModel):
    """任务上线申请：启用流程编排或定时节点。"""

    target_type: Literal["orchestration", "cron_node"]
    target_id: int = Field(ge=1, description="上线目标ID")
    reason: str = Field(min_length=1, max_length=500, description="申请原因")

    @field_validator("reason", mode="before")
    @classmethod
    def strip_reason(cls, value: object) -> object:
        return _strip_text(value)



class ApprovalCreateSchema(BaseModel):
    """提交审批申请。"""

    template_code: str = Field(min_length=1, max_length=32)
    payload: dict[str, Any] = Field(default_factory=dict)


class ApprovalCommentSchema(BaseModel):
    """通过时可选的审批意见。"""

    comment: str = Field(default="", max_length=500)

    @field_validator("comment", mode="before")
    @classmethod
    def strip_comment(cls, value: object) -> object:
        return _strip_text(value)


class ApprovalRejectSchema(BaseModel):
    """驳回必须填写意见。"""

    comment: str = Field(min_length=1, max_length=500)

    @field_validator("comment", mode="before")
    @classmethod
    def strip_comment(cls, value: object) -> object:
        return _strip_text(value)


class ApprovalTemplateSchema(BaseModel):
    """可发起的审批模板。"""

    code: str
    title: str
    description: str


class ApprovalStepOutSchema(BaseSchema):
    """审批步骤输出。"""

    request_id: int
    step_no: int
    title: str
    candidate_ids: list[int] = Field(default_factory=list)
    status: str
    handler_id: int | None = None
    handler_name: str | None = None
    comment: str | None = None
    handled_time: DateTimeStr | None = None


class ApprovalEventOutSchema(BaseSchema):
    """审批事件输出。"""

    request_id: int
    event: str
    operator_id: int | None = None
    operator_name: str | None = None
    comment: str | None = None


class ApprovalOutSchema(BaseSchema):
    """审批申请输出，列表和详情共用。"""

    template_code: str
    title: str
    applicant_id: int
    applicant_name: str
    dept_id: int | None = None
    payload: dict[str, Any] = Field(default_factory=dict)
    summary: str = ""
    status: str
    current_step: int = 1
    total_steps: int = 1
    result: dict[str, Any] | None = None
    finished_time: DateTimeStr | None = None
    steps: list[ApprovalStepOutSchema] = Field(default_factory=list)
    events: list[ApprovalEventOutSchema] = Field(default_factory=list)


class ApprovalCountSchema(BaseModel):
    """当前用户待我审批数量。"""

    pending: int = Field(default=0, ge=0)


class ApprovalOptionSchema(BaseModel):
    """审批申请表单的候选项。"""

    id: int
    name: str
    code: str | None = None


class ApprovalOptionsOutSchema(BaseModel):
    """审批申请表单需要的选项集合。"""

    roles: list[ApprovalOptionSchema] = Field(default_factory=list)
    users: list[ApprovalOptionSchema] = Field(default_factory=list)
    orchestrations: list[ApprovalOptionSchema] = Field(default_factory=list)
    nodes: list[ApprovalOptionSchema] = Field(default_factory=list)
