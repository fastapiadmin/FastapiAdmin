"""AI 智能体中心 Schema。"""

from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.core.base_schema import BaseQueryParam, BaseSchema

CODE_PATTERN = r"^[a-z][a-z0-9_]{1,63}$"


class _CodeMixin(BaseModel):
    code: str = Field(..., min_length=2, max_length=64, description="编码")

    @field_validator("code")
    @classmethod
    def _code(cls, value: str) -> str:
        import re

        value = value.strip()
        if not re.fullmatch(CODE_PATTERN, value):
            raise ValueError("编码需以小写字母开头，仅含小写字母、数字、下划线")
        return value


class AiAgentCreateSchema(_CodeMixin):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    instructions: str | None = Field(default=None, max_length=20000)
    llm_config: dict | None = None
    tool_keys: list[str] = Field(default_factory=list)
    skill_codes: list[str] = Field(default_factory=list)
    mcp_server_codes: list[str] = Field(default_factory=list)
    visibility: str = Field(default="public", pattern="^(public|admin|roles)$")
    role_ids: list[int] = Field(default_factory=list)
    dept_id: int | None = None
    status: int = Field(default=0, ge=0, le=1)


class AiAgentUpdateSchema(AiAgentCreateSchema):
    pass


class AiAgentOutSchema(AiAgentCreateSchema, BaseSchema):
    model_config = ConfigDict(from_attributes=True)


class AiAgentQueryParam(BaseQueryParam):
    name: str | None = Field(None, json_schema_extra={"q": "like"})
    code: str | None = Field(None, json_schema_extra={"q": "eq"})
    status: int | None = Field(None, json_schema_extra={"q": "eq"})


class AiTeamCreateSchema(_CodeMixin):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    mode: str = Field(default="coordinate", pattern="^(coordinate|route|broadcast|tasks)$")
    member_codes: list[str] = Field(default_factory=list)
    instructions: str | None = Field(default=None, max_length=20000)
    dept_id: int | None = None
    max_iterations: int = Field(default=10, ge=1, le=30)
    enable_planning: bool = False
    enable_reflection: bool = False
    max_reflections: int = Field(default=2, ge=1, le=3)
    status: int = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def _planning(self):
        if self.enable_planning and self.mode != "tasks":
            self.mode = "tasks"
        return self


class AiTeamUpdateSchema(AiTeamCreateSchema):
    pass


class AiTeamOutSchema(AiTeamCreateSchema, BaseSchema):
    model_config = ConfigDict(from_attributes=True)


class AiTeamQueryParam(BaseQueryParam):
    name: str | None = Field(None, json_schema_extra={"q": "like"})
    code: str | None = Field(None, json_schema_extra={"q": "eq"})
    status: int | None = Field(None, json_schema_extra={"q": "eq"})


class AiSkillCreateSchema(_CodeMixin):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    instructions: str = Field(..., min_length=1, max_length=20000)
    status: int = Field(default=0, ge=0, le=1)


class AiSkillUpdateSchema(AiSkillCreateSchema):
    pass


class AiSkillOutSchema(AiSkillCreateSchema, BaseSchema):
    model_config = ConfigDict(from_attributes=True)


class AiSkillQueryParam(BaseQueryParam):
    name: str | None = Field(None, json_schema_extra={"q": "like"})
    code: str | None = Field(None, json_schema_extra={"q": "eq"})
    status: int | None = Field(None, json_schema_extra={"q": "eq"})


class AiTeamRunSchema(BaseModel):
    message: str = Field(..., min_length=1, max_length=10000)
    session_id: str | None = Field(default=None, max_length=100)


class AiMcpCreateSchema(_CodeMixin):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    transport: str = Field(default="streamable-http", pattern="^(stdio|sse|streamable-http)$")
    command: str | None = Field(default=None, max_length=2000)
    url: str | None = Field(default=None, max_length=500)
    allowed_tools: list[str] = Field(default_factory=list)
    tool_permissions: dict[str, str] = Field(default_factory=dict)
    confirm_tools: list[str] = Field(default_factory=list)
    timeout_seconds: int = Field(default=10, ge=1, le=120)
    status: int = Field(default=0, ge=0, le=1)

    @field_validator("url")
    @classmethod
    def _validate_url(cls, value: str | None) -> str | None:
        """HTTP/SSE 传输地址必须是合法的 HTTP(S) URL。"""
        if value is None:
            return value
        value = value.strip()
        if not value:
            return value
        parsed = urlparse(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("MCP 地址必须为合法的 HTTP/HTTPS URL")
        return value

    @model_validator(mode="after")
    def _endpoint(self):
        if self.transport == "stdio" and not (self.command or "").strip():
            raise ValueError("stdio 必须填写启动命令")
        if self.transport != "stdio" and not (self.url or "").strip():
            raise ValueError("SSE/HTTP 必须填写地址")
        if self.tool_permissions and not self.allowed_tools:
            raise ValueError("配置工具权限映射时必须同时填写工具白名单")
        if self.confirm_tools and self.allowed_tools and (set(self.confirm_tools) - set(self.allowed_tools)):
            raise ValueError("需确认工具必须在工具白名单内")
        return self


class AiMcpUpdateSchema(AiMcpCreateSchema):
    pass


class AiMcpOutSchema(AiMcpCreateSchema, BaseSchema):
    model_config = ConfigDict(from_attributes=True)

    @field_validator("confirm_tools", mode="before")
    @classmethod
    def _confirm_tools_none(cls, value):
        """历史行在新增列后为 NULL，输出时按空名单处理。"""
        return [] if value is None else value


class AiMcpQueryParam(BaseQueryParam):
    name: str | None = Field(None, json_schema_extra={"q": "like"})
    code: str | None = Field(None, json_schema_extra={"q": "eq"})
    status: int | None = Field(None, json_schema_extra={"q": "eq"})


class AiMcpDailyStatSchema(BaseModel):
    date: str
    calls: int
    errors: int


class AiMcpStatsItemSchema(BaseModel):
    path: str
    server_code: str = "unknown"
    server_name: str = "未知服务"
    tool: str = ""
    calls: int
    success: int
    errors: int
    avg_ms: float
    last_time: str | None = None


class AiMcpTestSchema(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)


class AiToolOptionSchema(BaseModel):
    name: str
    description: str


class AiDeptOptionSchema(BaseModel):
    value: int
    label: str


class AiWorkflowCreateSchema(_CodeMixin):
    name: str = Field(..., min_length=1, max_length=64)
    description: str | None = Field(default=None, max_length=2000)
    steps: list[dict] = Field(default_factory=list)
    status: int = Field(default=0, ge=0, le=1)

    @model_validator(mode="after")
    def _steps(self):
        if not self.steps:
            raise ValueError("至少配置一个 Workflow 步骤")
        for step in self.steps:
            if not isinstance(step, dict) or not str(step.get("team_code") or "").strip():
                raise ValueError("每个 Workflow 步骤必须填写 team_code")
        return self


class AiWorkflowUpdateSchema(AiWorkflowCreateSchema):
    pass


class AiWorkflowOutSchema(AiWorkflowCreateSchema, BaseSchema):
    model_config = ConfigDict(from_attributes=True)


class AiWorkflowResumeSchema(BaseModel):
    run_id: str = Field(..., min_length=8, max_length=100)
    session_id: str = Field(..., min_length=1, max_length=100)
    step_id: str = Field(..., min_length=1, max_length=100)
    confirmed: bool = True


class AiWorkflowQueryParam(BaseQueryParam):
    name: str | None = Field(None, json_schema_extra={"q": "like"})
    code: str | None = Field(None, json_schema_extra={"q": "eq"})
    status: int | None = Field(None, json_schema_extra={"q": "eq"})


class AiWorkflowRunOutSchema(BaseSchema):
    model_config = ConfigDict(from_attributes=True)
    workflow_id: int | None = None
    workflow_code: str
    agno_run_id: str | None = None
    requirements: list[dict] = Field(default_factory=list)
    workflow_name: str
    session_id: str | None = None
    status: str
    input_message: str | None = None
    content: str | None = None
    steps: list[dict] = Field(default_factory=list)
    error: str | None = None
    duration_ms: int = 0


class AiWorkflowRunQueryParam(BaseQueryParam):
    workflow_code: str | None = Field(None, json_schema_extra={"q": "eq"})
    status: str | None = Field(None, json_schema_extra={"q": "eq"})
