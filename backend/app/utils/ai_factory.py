import re
from typing import Any

from agno.agent import Agent
from agno.guardrails import PIIDetectionGuardrail, PromptInjectionGuardrail
from agno.models.openai.like import OpenAILike
from agno.team import Team

from app.config.setting import settings


class AgnoFactory:
    """Agno 工厂类 - 统一管理 Agent、Team 创建逻辑"""

    # 配置常量
    AGENT_DESCRIPTION = "你是一个有用的AI助手，可以帮助用户回答问题和提供帮助。"
    # 输入安全：中英文提示词注入模式 + 邮箱/中国手机号脱敏
    _INJECTION_PATTERNS = [
        "ignore previous instructions",
        "ignore your instructions",
        "system prompt",
        "jailbreak",
        "developer mode",
        "忽略之前的指令",
        "忽略以上",
        "忽略前面的要求",
        "系统提示词",
        "越狱",
        "开发者模式",
    ]
    _GUARDRAILS = [
        PromptInjectionGuardrail(injection_patterns=_INJECTION_PATTERNS),
        PIIDetectionGuardrail(
            mask_pii=True,
            enable_ssn_check=False,
            enable_credit_card_check=False,
            enable_email_check=True,
            enable_phone_check=False,
            custom_patterns={"CN_PHONE": re.compile(r"\b1[3-9]\d{9}\b")},
        ),
    ]

    AGENT_INSTRUCTIONS = [
        "保持回答简洁明了",
        "如果不确定，请说明",
        "需要系统数据时优先调用提供的工具，不要声称无法访问系统数据",
        "使用知识库检索结果时，在回答末尾列出引用文档标题",
    ]
    AGENT_EXPECTED_OUTPUT = "中文回答"
    AGENT_TEMPERATURE = 0.7
    NUM_HISTORY_RUNS = 3
    REQUEST_TIMEOUT = 60.0  # LLM 请求总超时（秒），流式响应需放长
    CONNECT_TIMEOUT = 10.0  # TCP 连接超时（秒）

    def create_agent(
        self,
        user_id: str,
        team_id: str,
        session_id: str,
        db: Any | None = None,
        model_config: dict[str, Any] | None = None,
        tools: list[Any] | None = None,
    ) -> Team:
        """创建带 Agent 的 Team 实例。

        参数:
        - user_id (str): 用户标识。
        - team_id (str): 团队标识。
        - session_id (str): 会话 ID。
        - db (Any | None): Agno 持久化数据库实例，可选。
        - model_config (dict | None): 运行时模型配置，覆盖系统默认。
            支持字段：base_url, api_key, model_id, temperature。
        - tools (list[Any] | None): 需要注入给 Agent 的工具（**只读工具**，由调用方按开关决定）。

        返回:
        - Team: 配置好的 Team。
        """
        # 优先使用运行时配置，否则 fallback 到系统 settings
        base_url = settings.OPENAI_BASE_URL
        api_key = settings.OPENAI_API_KEY
        model_id = settings.OPENAI_MODEL
        temperature = self.AGENT_TEMPERATURE
        max_tokens: int | None = None
        top_p: float | None = None

        if model_config:
            base_url = model_config.get("base_url") or base_url
            api_key = model_config.get("api_key") or api_key
            model_id = model_config.get("model_id") or model_id
            if isinstance(model_config.get("temperature"), (int, float)):
                temperature = float(model_config["temperature"])
            if isinstance(model_config.get("max_tokens"), int) and model_config["max_tokens"] > 0:
                max_tokens = int(model_config["max_tokens"])
            if isinstance(model_config.get("top_p"), (int, float)):
                top_p = float(model_config["top_p"])

        # 创建 Agent
        fastapiadmin_agent = Agent(
            id=user_id,
            name="fastapiadmin_agent",
            role="You are a helpful AI assistant",
            description=self.AGENT_DESCRIPTION,
            tools=list(tools or []),
        )

        # 生成参数为空时不传入，保留服务商默认值
        model_kwargs: dict[str, Any] = {
            "id": model_id,
            "api_key": api_key,
            "base_url": base_url,
            "temperature": temperature,
            "timeout": self.REQUEST_TIMEOUT,
        }
        if max_tokens is not None:
            model_kwargs["max_tokens"] = max_tokens
        if top_p is not None:
            model_kwargs["top_p"] = top_p

        # 创建 Team
        fastapiadmin_team = Team(
            id=team_id,
            user_id=user_id,
            session_id=session_id,
            model=OpenAILike(**model_kwargs),
            members=[fastapiadmin_agent],
            tools=list(tools or []),
            pre_hooks=list(self._GUARDRAILS),
            instructions=self.AGENT_INSTRUCTIONS,
            expected_output=self.AGENT_EXPECTED_OUTPUT,
            add_datetime_to_context=True,
            add_history_to_context=True,
            markdown=True,
            stream_events=True,
            stream_member_events=False,
            num_history_runs=self.NUM_HISTORY_RUNS,
            input_schema=None,
            output_schema=None,
            parse_response=True,
            read_chat_history=True,
            db=db,
        )

        return fastapiadmin_team
