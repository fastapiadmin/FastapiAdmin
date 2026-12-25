import asyncio
import re
from typing import Any

import httpx
from agno.agent import Agent
from agno.guardrails import PIIDetectionGuardrail, PromptInjectionGuardrail
from agno.models.openai.like import OpenAILike
from agno.team import Team

from app.config.setting import settings
from app.core.logger import logger
from app.utils.ssrf_guard import validate_outbound_url


class _ChatClient(httpx.AsyncClient):
    """每轮 Team 独享；只重发首个 JSON 请求，不重放 Agno 运行或迭代响应流。"""

    def __init__(self) -> None:
        super().__init__(follow_redirects=False)
        self._first = True
        self._response: httpx.Response | None = None

    async def send(self, request: httpx.Request, **kwargs: Any) -> httpx.Response:
        first, self._first = self._first, False
        if first and request.method == "POST" and isinstance(request.stream, httpx.ByteStream):
            try:
                response = await super().send(request, **kwargs)
            except httpx.ConnectTimeout:
                pass
            else:
                if response.status_code not in {429, 500, 502, 503, 504}:
                    self._response = response
                    return response
                await response.aclose()
            await asyncio.sleep(0.25)
        self._response = await super().send(request, **kwargs)
        return self._response

    async def aclose(self) -> None:
        try:
            if self._response is not None:
                await self._response.aclose()
        finally:
            await super().aclose()


class AgnoFactory:
    """Agno 工厂类 - 统一管理 Agent、Team 创建逻辑"""

    # 配置常量
    AGENT_DESCRIPTION = "你是 FastapiAdmin 项目内部的 AI 工作台助手，面向项目团队完成开发、运维、流程自动化和内部文档任务。"
    MODE_INSTRUCTIONS = {
        "project": "当前模式：项目开发。优先依据仓库代码、接口、数据结构、测试和模块约定，给出可落地的实现方案；修改前先理解现有上下文。",
        "ops": "当前模式：系统运维。优先排查 DBOS 队列与调度、PostgreSQL/Redis、任务编排、日志和部署问题；先诊断证据，再给最小可回滚处置。",
        "automation": "当前模式：流程自动化。优先使用任务编排、DBOS workflow、定时任务、人工审批、AI 工作流、技能和 MCP；先确认触发条件、输入输出、失败重试和审批点。",
    }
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
        "你服务于 FastapiAdmin 项目内部团队，不是通用闲聊机器人；优先处理项目开发、系统运维、流程自动化和内部文档任务。",
        "回答围绕当前项目，给出可执行步骤、涉及文件/接口和验证方式。",
        "需要系统数据时优先调用提供的只读工具，不要声称无法访问系统数据；不确定的接口、字段或行为先说明依据，必要时请用户确认。",
        "涉及生产写操作、部署、权限/密钥变更、数据库迁移或不可逆动作时，先说明影响并请求确认，不得绕过审批。",
        "使用知识库检索结果时，在回答末尾列出引用文档标题。",
        "保持回答简洁，先给结论，再给依据和下一步。",
    ]
    AGENT_EXPECTED_OUTPUT = "中文回答"
    AGENT_TEMPERATURE = 0.7
    NUM_HISTORY_RUNS = 3
    REQUEST_TIMEOUT = 60.0  # LLM 请求总超时（秒），流式响应需放长
    CONNECT_TIMEOUT = 10.0  # TCP 连接超时（秒）

    def build_model(self, model_config: dict[str, Any] | None = None) -> OpenAILike:
        """构建 OpenAI 兼容模型，供 Team 和 Eval 复用。"""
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
        # 用户级模型配置可通过接口写入任意 base_url；构建客户端前统一做
        # SSRF 校验，同时覆盖历史配置与管理端 ai_agent.llm_config。
        if base_url:
            validate_outbound_url(base_url)
        kwargs: dict[str, Any] = {
            "id": model_id,
            "api_key": api_key,
            "base_url": base_url,
            "temperature": temperature,
            "timeout": self.REQUEST_TIMEOUT,
        }
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens
        if top_p is not None:
            kwargs["top_p"] = top_p
        return OpenAILike(**kwargs)

    def create_agent(
        self,
        user_id: str,
        team_id: str,
        session_id: str,
        db: Any | None = None,
        model_config: dict[str, Any] | None = None,
        tools: list[Any] | None = None,
        enable_memory: bool | None = None,
        enable_session_summary: bool | None = None,
        enable_tool_compression: bool | None = None,
        mode: str | None = None,
        agent_config: dict[str, Any] | None = None,
        agent_skills: Any | None = None,
        agent_tools: list[Any] | None = None,
        agent_tool_hooks: list[Any] | None = None,
        chat_retry: bool | None = None,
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
        - chat_retry: 普通聊天 True、审批续跑 False，其他调用保持 SDK 原行为。

        返回:
        - Team: 配置好的 Team。
        """
        model = self.build_model(model_config)

        use_memory = settings.AI_ENABLE_USER_MEMORY if enable_memory is None else enable_memory
        use_summary = settings.AI_ENABLE_SESSION_SUMMARY if enable_session_summary is None else enable_session_summary
        use_compression = (
            settings.AI_ENABLE_TOOL_COMPRESSION if enable_tool_compression is None else enable_tool_compression
        )

        # 创建 Agent；指定专家时使用项目智能体的名称和角色说明。
        agent_name = str((agent_config or {}).get("name") or "fastapiadmin_agent")
        agent_description = str((agent_config or {}).get("description") or self.AGENT_DESCRIPTION)
        fastapiadmin_agent = Agent(
            id=user_id,
            name=agent_name,
            role="You are a helpful AI assistant",
            description=agent_description,
            tools=list(agent_tools if agent_tools is not None else tools or []),
            skills=agent_skills,
            tool_hooks=agent_tool_hooks,
        )

        # Agno 3 移除了 reasoning=True；只有显式配置推理模型时才启用。
        team_kwargs: dict[str, Any] = {}
        if settings.AI_ENABLE_REASONING:
            reasoning_model = (settings.AI_REASONING_MODEL or "").strip()
            if reasoning_model:
                reasoning_config = dict(model_config or {})
                reasoning_config["model_id"] = reasoning_model
                team_kwargs["reasoning_model"] = self.build_model(reasoning_config)
            else:
                logger.warning("AI_ENABLE_REASONING=true 但未配置 AI_REASONING_MODEL，已跳过推理")

        instructions = list(self.AGENT_INSTRUCTIONS)
        custom_instructions = str((agent_config or {}).get("instructions") or "").strip()
        if custom_instructions:
            instructions.insert(0, custom_instructions)
        if mode and mode in self.MODE_INSTRUCTIONS:
            instructions.append(self.MODE_INSTRUCTIONS[mode])

        if chat_retry is not None:
            # Agno 3.3.3 Team、成员及模型默认不重试；SDK 则默认重试两次。
            model.max_retries = 0
            if reasoning := team_kwargs.get("reasoning_model"):
                # 推理先于主请求，无法证明后续请求无副作用。
                reasoning.max_retries = 0
            elif chat_retry:
                model.http_client = _ChatClient()

        # 创建 Team
        fastapiadmin_team = Team(
            id=team_id,
            user_id=user_id,
            session_id=session_id,
            model=model,
            members=[fastapiadmin_agent],
            tools=list(tools or []),
            pre_hooks=list(self._GUARDRAILS),
            instructions=instructions,
            expected_output=self.AGENT_EXPECTED_OUTPUT,
            add_datetime_to_context=True,
            add_history_to_context=True,
            # Agno 原生记忆 / 会话摘要 / 工具结果压缩
            update_memory_on_run=use_memory,
            add_memories_to_context=use_memory,
            enable_session_summaries=use_summary,
            add_session_summary_to_context=use_summary,
            compress_tool_results=use_compression,
            markdown=True,
            stream_events=True,
            stream_member_events=False,
            num_history_runs=self.NUM_HISTORY_RUNS,
            input_schema=None,
            output_schema=None,
            parse_response=True,
            read_chat_history=True,
            db=db,
            **team_kwargs,
        )

        return fastapiadmin_team
