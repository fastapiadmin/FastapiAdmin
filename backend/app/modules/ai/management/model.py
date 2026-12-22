"""AI 智能体中心数据模型。"""

from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.base_model import JSONType, ModelMixin, UserMixin


class AiAgentModel(ModelMixin, UserMixin):
    """可复用的 AI 智能体定义。"""

    __tablename__: str = "ai_agent_definition"
    __table_args__: dict[str, str] = {"comment": "AI智能体定义表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="名称")
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True, comment="编码")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="说明")
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True, comment="角色指令")
    llm_config: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="模型配置")
    tool_keys: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="工具白名单")
    skill_codes: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="技能编码")
    mcp_server_codes: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="MCP服务编码")
    visibility: Mapped[str] = mapped_column(String(16), default="public", nullable=False, comment="public/admin/roles")
    role_ids: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="可见角色")
    dept_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="所属部门")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:启用 1:停用)")


class AiTeamModel(ModelMixin, UserMixin):
    """AI 智能团队定义。"""

    __tablename__: str = "ai_team_definition"
    __table_args__: dict[str, str] = {"comment": "AI智能团队定义表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="名称")
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True, comment="编码")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="说明")
    mode: Mapped[str] = mapped_column(String(16), default="coordinate", nullable=False, comment="协作模式")
    member_codes: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="成员智能体编码")
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True, comment="团队指令")
    dept_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="所属部门")
    max_iterations: Mapped[int] = mapped_column(Integer, default=10, nullable=False, comment="最大迭代")
    enable_planning: Mapped[bool] = mapped_column(default=False, nullable=False, comment="任务规划")
    enable_reflection: Mapped[bool] = mapped_column(default=False, nullable=False, comment="反思")
    max_reflections: Mapped[int] = mapped_column(Integer, default=2, nullable=False, comment="最大反思轮次")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:启用 1:停用)")


class AiSkillModel(ModelMixin, UserMixin):
    """可复用的提示词技能。"""

    __tablename__: str = "ai_skill_definition"
    __table_args__: dict[str, str] = {"comment": "AI技能定义表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="名称")
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True, comment="编码")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="说明")
    instructions: Mapped[str] = mapped_column(Text, nullable=False, comment="技能提示词")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:启用 1:停用)")


class AiMcpServerModel(ModelMixin, UserMixin):
    """外部 MCP Server 登记。"""

    __tablename__: str = "ai_mcp_server"
    __table_args__: dict[str, str] = {"comment": "AI MCP服务表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="名称")
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True, comment="编码")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="说明")
    transport: Mapped[str] = mapped_column(String(16), default="streamable-http", nullable=False, comment="stdio/sse/streamable-http")
    command: Mapped[str | None] = mapped_column(Text, nullable=True, comment="stdio 启动命令")
    url: Mapped[str | None] = mapped_column(String(500), nullable=True, comment="SSE/HTTP 地址")
    allowed_tools: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="工具白名单")
    tool_permissions: Mapped[dict | None] = mapped_column(JSONType, nullable=True, comment="工具->权限映射")
    confirm_tools: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="需人工确认的工具名")
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=10, nullable=False, comment="连接超时")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:启用 1:停用)")


class AiWorkflowModel(ModelMixin, UserMixin):
    """可编排的 AI Workflow 定义。"""

    __tablename__: str = "ai_workflow_definition"
    __table_args__: dict[str, str] = {"comment": "AI Workflow定义表"}

    name: Mapped[str] = mapped_column(String(64), nullable=False, comment="名称")
    code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True, comment="编码")
    description: Mapped[str | None] = mapped_column(Text, nullable=True, comment="说明")
    steps: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="步骤：team_code/message")
    status: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="状态(0:启用 1:停用)")


class AiWorkflowRunModel(ModelMixin, UserMixin):
    """AI Workflow 单次运行记录。"""

    __tablename__: str = "ai_workflow_run"
    __table_args__: dict[str, str] = {"comment": "AI Workflow运行记录表"}

    workflow_id: Mapped[int | None] = mapped_column(Integer, nullable=True, index=True, comment="Workflow定义ID")
    workflow_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True, comment="Workflow编码")
    workflow_name: Mapped[str] = mapped_column(String(64), nullable=False, comment="Workflow名称")
    agno_run_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True, comment="Agno运行ID")
    requirements: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="待确认要求")
    session_id: Mapped[str | None] = mapped_column(String(100), nullable=True, index=True, comment="会话ID")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="running", comment="success/partial/failed")
    input_message: Mapped[str | None] = mapped_column(Text, nullable=True, comment="初始任务")
    content: Mapped[str | None] = mapped_column(Text, nullable=True, comment="最终输出")
    steps: Mapped[list | None] = mapped_column(JSONType, nullable=True, comment="步骤结果")
    error: Mapped[str | None] = mapped_column(Text, nullable=True, comment="错误")
    duration_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False, comment="耗时毫秒")
