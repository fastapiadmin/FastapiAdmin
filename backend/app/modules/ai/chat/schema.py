from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator

from app.config.setting import settings
from app.core.base_schema import BaseQueryParam, BaseSchema, UserByQueryParam

ChatMode = Literal["project", "ops", "automation"]
ChatCode = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
ReadinessStatus = Literal["configured", "missing", "unknown"]


class AiReadinessSchema(BaseModel):
    """仅本地配置状态，不代表远端连通性。"""

    chat: ReadinessStatus
    knowledge: ReadinessStatus
    mcp: ReadinessStatus


class ChatSelection(BaseModel):
    """省略时沿用当前会话；空数组仅清空显式选择，不修改专家配置。"""

    mode: ChatMode | None = None
    agent_code: str | None = Field(None, max_length=64, description="空字符串切换回默认助手")
    skill_codes: list[ChatCode] | None = Field(None, max_length=100)
    mcp_server_codes: list[ChatCode] | None = Field(None, max_length=100)


class ChatQuerySchema(ChatSelection):
    """WebSocket聊天查询模型"""

    message: str | None = Field("", max_length=settings.AI_CHAT_MAX_MESSAGE_LENGTH, description="消息内容（停止时可为空）")
    session_id: str | None = Field(None, description="会话ID")
    files: list[dict[str, Any]] | None = Field(None, description="文件信息")
    action: str | None = Field(None, description="动作类型：stop=停止生成 | None=对话")
    use_tools: bool = Field(False, description="是否启用只读工具（服务器状态/存储源/任务/Redis 键名）")


class ChatSessionUpdateSchema(BaseModel):
    """仅允许重命名，不修改会话的记忆选择。"""

    title: str = Field(..., min_length=1, max_length=200, description="会话标题")

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("会话标题不能为空")
        return v


class ChatSessionCreateSchema(ChatSessionUpdateSchema):
    """创建会话时可禁用长期记忆，否则继承平台设置。"""

    disable_memory: bool = Field(False, description="此会话不读写长期记忆")


class ChatSessionMessageSchema(BaseModel):
    """会话消息模型"""

    id: str | None = Field(None, description="消息ID")
    role: str = Field(..., description="消息角色")
    content: str = Field(..., description="消息内容")
    created_at: int | None = Field(None, description="创建时间(Unix时间戳)")

    model_config = ConfigDict(from_attributes=True)


class ChatSessionOutSchema(BaseModel):
    """会话响应模型（extra=allow 保留 agno 原始字段供前端使用）"""

    model_config = ConfigDict(from_attributes=True, extra="allow")

    session_id: str = Field(..., description="会话ID")
    title: str | None = Field(None, description="会话标题")
    summary: str | None = Field(None, description="会话摘要")
    message_count: int = Field(default=0, description="消息数量")
    messages: list[ChatSessionMessageSchema] = Field(default_factory=list, description="消息列表（列表接口为空）")
    created_at: int | None = Field(None, description="创建时间(Unix时间戳)")
    updated_at: int | None = Field(None, description="更新时间(Unix时间戳)")
    created_time: str | None = Field(None, description="创建时间")
    updated_time: str | None = Field(None, description="更新时间")
    agent_code: str | None = Field(None, description="绑定的专家编码")
    agent_name: str | None = Field(None, description="绑定的专家名称")
    disable_memory: bool = Field(False, description="此会话已选择禁用长期记忆")
    mode: ChatMode = "project"
    skill_codes: list[str] = Field(default_factory=list)
    mcp_server_codes: list[str] = Field(default_factory=list)


class ChatSessionQueryParam(BaseQueryParam, UserByQueryParam):
    """会话查询参数"""

    title: str | None = Field(None, description="会话标题", json_schema_extra={"q": "like"})


class AiChatRequestSchema(ChatSelection):
    """AI 对话请求模型（非流式）"""

    message: str = Field(..., min_length=1, max_length=settings.AI_CHAT_MAX_MESSAGE_LENGTH, description="用户消息内容")
    session_id: str | None = Field(None, description="会话ID，不传则创建新会话")
    use_tools: bool = Field(False, description="是否启用只读工具（服务器状态/存储源/任务/Redis 键名）")

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("用户消息内容不能为空")
        return v


class AiChatResponseSchema(BaseModel):
    """AI 对话响应模型（非流式）"""

    response: str = Field(..., description="AI 回复内容")
    session_id: str = Field(..., description="会话ID")
    function_calls: list[dict[str, Any]] | None = Field(None, description="函数调用信息")
    action: dict[str, Any] | None = Field(None, description="建议执行的操作")


class AiModelEndpointSchema(BaseModel):
    """OpenAI 兼容接口的接入信息（探测类请求共用：不落库）"""

    base_url: str = Field(..., min_length=1, max_length=500, description="API Base URL，如 https://api.openai.com/v1")
    api_key: str = Field(..., min_length=1, max_length=500, description="API 密钥")

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v.startswith(("http://", "https://")):
            raise ValueError("Base URL 必须以 http:// 或 https:// 开头")
        return v


class AiModelProbeSchema(AiModelEndpointSchema):
    """拉取模型列表的入参（按填写中的接口与密钥探测，不落库）"""

    api_key: str | None = Field(default=None, max_length=500, description="API 密钥；也可用 config_id 复用已保存密钥")
    config_id: str | None = Field(default=None, max_length=64, description="当前用户的模型配置 ID；留空 api_key 时使用")

    @field_validator("api_key", "config_id", mode="before")
    @classmethod
    def validate_optional_probe_input(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v

    @model_validator(mode="after")
    def validate_probe_credential(self) -> "AiModelProbeSchema":
        if not self.api_key and not self.config_id:
            raise ValueError("API Key 不能为空，请填写密钥或选择已保存的模型配置")
        return self


class AiModelTestSchema(AiModelProbeSchema):
    """连通性测试入参（按填写中的接口/密钥/模型探测，不落库）"""

    model_id: str = Field(..., min_length=1, max_length=100, description="模型 ID")

    @field_validator("model_id")
    @classmethod
    def validate_model_id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("模型 ID 不能为空")
        return v


class AiModelOptionSchema(BaseModel):
    """接口返回的可用模型"""

    id: str = Field(..., description="模型 ID")
    owned_by: str | None = Field(default=None, description="提供方（接口返回时才有）")


class AiModelTestResultSchema(BaseModel):
    """连通性测试结果"""

    ok: bool = Field(..., description="是否连通")
    model_id: str = Field(..., description="被测模型 ID")
    latency_ms: int = Field(..., description="往返耗时（毫秒）")


class AiModelConfigSchema(AiModelEndpointSchema):
    """AI 模型配置项（创建/更新共用）"""

    name: str = Field(..., min_length=1, max_length=50, description="配置名称（用户可读）")
    model_id: str = Field(..., min_length=1, max_length=100, description="模型 ID")
    temperature: float = Field(0.7, ge=0.0, le=2.0, description="温度参数")
    max_tokens: int | None = Field(None, ge=1, description="最大生成 token 数；为空使用服务商默认")
    top_p: float | None = Field(None, ge=0.0, le=1.0, description="核采样参数；为空使用服务商默认")

    @field_validator("model_id")
    @classmethod
    def validate_model_id(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("模型 ID 不能为空")
        return v


class AiModelConfigUpdateSchema(AiModelConfigSchema):
    """更新模型配置：api_key 可省略或留空，表示保留已保存的密钥。"""

    api_key: str | None = Field(default=None, max_length=500, description="API 密钥；留空表示不修改")

    @field_validator("api_key", mode="before")
    @classmethod
    def normalize_optional_api_key(cls, v: Any) -> Any:
        if isinstance(v, str):
            v = v.strip()
            return v or None
        return v


class AiModelConfigItemSchema(BaseModel):
    """带 ID 的模型配置项（存储与返回）"""

    id: str = Field(..., min_length=1, max_length=64, description="配置项唯一 ID")
    name: str = Field(..., description="配置名称（用户可读）")
    base_url: str = Field(..., description="API Base URL")
    model_id: str = Field(..., description="模型 ID")
    temperature: float = Field(0.7, description="温度参数")
    max_tokens: int | None = Field(None, description="最大生成 token 数")
    top_p: float | None = Field(None, description="核采样参数")
    has_api_key: bool = Field(False, description="是否已保存 API 密钥（不回显密钥本身）")
    created_time: str | None = Field(None, description="创建时间（ISO 字符串）")


class AiModelConfigListResponse(BaseModel):
    """模型配置列表响应"""

    items: list[AiModelConfigItemSchema] = Field(default_factory=list, description="配置项列表")
    active_id: str | None = Field(None, description="当前激活的配置项 ID；为空表示使用系统默认")


class AiToolConfirmSchema(BaseModel):
    """确认 Agno 暂停的写工具"""

    confirmation_id: str = Field(..., min_length=8, max_length=64, description="确认令牌")


class AiHitlTicketDecisionSchema(BaseModel):
    """通过系统工单确认或拒绝 AI 待确认项"""

    approved: bool = Field(..., description="True 确认并恢复执行；False 拒绝并关闭")


class AiToolPendingSchema(BaseModel):
    """待确认的 AI 写操作"""

    confirmation_id: str
    tool_name: str
    summary: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class AiKnowledgeIngestSchema(BaseModel):
    """知识库文本写入"""

    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=50000)
    source: str = Field(default="manual", max_length=100)
    visibility: str = Field(default="public", pattern="^(public|admin|roles)$")
    role_ids: list[int] = Field(default_factory=list)


class AiKnowledgeDeleteSchema(BaseModel):
    """知识库删除"""

    name: str = Field(..., min_length=1, max_length=200)


class AiKnowledgeUploadSchema(BaseModel):
    """知识库文件上传附加参数"""

    visibility: str = Field(default="public", pattern="^(public|admin)$")


class AiKnowledgeUpdateSchema(BaseModel):
    """知识库文档更新"""

    old_name: str = Field(..., min_length=1, max_length=200)
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1, max_length=50000)
    source: str = Field(default="manual", max_length=100)
    visibility: str = Field(default="public", pattern="^(public|admin|roles)$")
    role_ids: list[int] = Field(default_factory=list)


class AiKnowledgeReindexSchema(BaseModel):
    """知识库重新索引"""

    name: str = Field(..., min_length=1, max_length=200)


class AiRetrievalEvalCaseSchema(BaseModel):
    """单条检索评测用例"""

    query: str = Field(..., min_length=1, max_length=500)
    expected_title: str = Field(..., min_length=1, max_length=200)


class AiRetrievalEvalSchema(BaseModel):
    """知识库检索评测"""

    cases: list[AiRetrievalEvalCaseSchema] = Field(..., min_length=1, max_length=20)
    top_k: int = Field(default=5, ge=1, le=10)


class AiEvalCaseSetSchema(BaseModel):
    """保存评测用例集"""

    name: str = Field(..., min_length=1, max_length=200)
    cases: list[AiRetrievalEvalCaseSchema] = Field(..., min_length=1, max_length=50)


class AiEvalCaseSetDeleteSchema(BaseModel):
    """删除评测用例集"""

    record_id: int = Field(..., ge=1)


class AiEvalDeleteSchema(BaseModel):
    """删除评测记录"""

    record_id: int = Field(..., ge=1)


class AiEvalSuiteCaseSchema(BaseModel):
    input: str = Field(..., min_length=1, max_length=4000)
    criteria: str = Field(default="", max_length=2000)
    expected_tool_calls: list[str] = Field(default_factory=list, max_length=20)


class AiEvalSuiteSchema(BaseModel):
    name: str = Field(default="Agent 评测", min_length=1, max_length=200)
    team_code: str = Field(default="", max_length=64)
    min_pass_rate: float = Field(default=0.8, ge=0, le=1)
    cases: list[AiEvalSuiteCaseSchema] = Field(..., min_length=1, max_length=20)


class AiAnswerEvalSchema(BaseModel):
    """AI 回答质量评测"""

    query: str = Field(..., min_length=1, max_length=2000)
    answer: str = Field(..., min_length=1, max_length=30000)
    expected_answer: str = Field(default="", max_length=10000)
    criteria: str = Field(default="", max_length=2000)


class AiChatFeedbackSchema(BaseModel):
    """AI 回答反馈（👍/👎）"""

    session_id: str = Field(..., min_length=1, max_length=64)
    message_id: str = Field(..., min_length=1, max_length=64)
    question: str = Field(..., min_length=1, max_length=4000)
    answer: str = Field(..., min_length=1, max_length=30000)
    rating: Literal["up", "down"]
    comment: str = Field(default="", max_length=1000)


class AiChatFeedbackEvalSchema(BaseModel):
    """用已收集的回答反馈运行 Agno Eval Suite"""

    feedback_ids: list[int] = Field(..., min_length=1, max_length=20)
    min_pass_rate: float = Field(default=0.8, ge=0, le=1)


class AiMemoryDeleteSchema(BaseModel):
    """删除用户记忆"""

    memory_ids: list[str] = Field(default_factory=list)


class AiKnowledgeAskSchema(BaseModel):
    """知识库问答"""

    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=10)


class AiKnowledgeSearchSchema(BaseModel):
    """知识库检索"""

    query: str = Field(..., min_length=1, max_length=500)
    limit: int = Field(default=5, ge=1, le=10)


class AiOpsDigestSchema(BaseModel):
    """AI 运维值班摘要"""

    session_id: str
    summary: str
    anomalies: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    risk: str = "unknown"
    metrics: dict[str, Any] = Field(default_factory=dict)


class AiOpsFollowupStartSchema(BaseModel):
    """原生 HITL 跟进流程的暂停结果"""

    run_id: str
    session_id: str
    confirmation_message: str | None = None
    digest: dict[str, Any] = Field(default_factory=dict)


class AiOpsFollowupPendingSchema(BaseModel):
    """待确认的 HITL 跟进流程"""

    run_id: str
    session_id: str | None = None
    summary: str = ""
    anomalies: list[str] = Field(default_factory=list)
    actions: list[str] = Field(default_factory=list)
    risk: str = "unknown"
    confirmation_message: str | None = None


class AiOpsFollowupConfirmSchema(BaseModel):
    """确认原生 HITL 跟进流程"""

    run_id: str = Field(..., min_length=8, max_length=64)


class AiTaskArtifactCreateSchema(BaseModel):
    """保存任务结果正文。"""

    task_type: Literal["chat", "workflow"]
    task_id: str = Field(..., min_length=1, max_length=100)
    task_title: str | None = Field(default=None, max_length=200)
    name: str = Field(..., min_length=1, max_length=200)
    format: Literal["markdown", "json", "text"] = "markdown"
    content: str = Field(..., max_length=500000)


class AiTaskArtifactOutSchema(BaseSchema):
    """任务结果或附件记录。"""

    model_config = ConfigDict(from_attributes=True)

    task_type: str
    task_id: str
    task_title: str | None = None
    name: str
    kind: str
    format: str | None = None
    content: str | None = None
    file_path: str | None = None
    file_url: str | None = None
    file_name: str | None = None
    file_size: int | None = None
    created_id: int | None = None


class AiToolSchema(BaseModel):
    """AI 工具清单项（含权限/风险元数据）"""

    name: str = Field(..., description="工具名")
    description: str = Field(..., description="工具用途（给模型与用户看）")
    permission: str = Field(default="", description="调用该工具所需的接口权限")
    risk: str = Field(default="read", description="风险级别：read / write / dangerous")
    requires_confirmation: bool = Field(default=False, description="写操作是否需要用户确认")
