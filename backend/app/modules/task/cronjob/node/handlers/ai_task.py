"""定时 AI 任务：在调度器线程池中通过 Agno Agent 同步执行一次对话。

调度器线程池没有运行中的事件循环，因此这里用 asyncio.run 跑一次性的 Agent，
而不复用异步 ChatService；统一使用服务端 OPENAI_* 配置，任务结果写入调度器执行记录。
"""

from __future__ import annotations

import asyncio
from typing import Any

from app.config.setting import settings
from app.core.logger import logger

from .base import HandlerParam, HandlerSpec


def prompt(
    prompt: str,
    system: str = "",
    model: str = "",
    timeout: int = 60,
) -> dict[str, Any]:
    """用 Agno Agent 执行一次同步 AI 对话，返回模型文本。

    参数:
    - prompt (str): 用户提示词。
    - system (str): 可选系统提示词（Agno Agent instructions）。
    - model (str): 可选模型名，默认使用 OPENAI_MODEL。
    - timeout (int): 请求超时秒数，1–120。
    """
    text = str(prompt or "").strip()
    if not text:
        raise ValueError("prompt 不能为空")
    if not settings.OPENAI_API_KEY:
        raise ValueError("未配置 OPENAI_API_KEY，无法执行定时 AI 任务")
    model_name = (model or settings.OPENAI_MODEL or "").strip()
    if not model_name:
        raise ValueError("未配置 OPENAI_MODEL，无法执行定时 AI 任务")
    timeout_seconds = max(1, min(int(timeout or 60), 120))

    from agno.agent import Agent

    from app.utils.ai_factory import AgnoFactory

    agno_model = AgnoFactory().build_model({"model_id": model_name})
    agno_model.timeout = float(timeout_seconds)
    instructions = str(system or "").strip() or None
    agent = Agent(model=agno_model, instructions=instructions)
    run = asyncio.run(agent.arun(text))
    content = str(getattr(run, "content", None) or "").strip()
    if not content:
        raise ValueError("AI 接口未返回有效内容")
    logger.info("定时 AI 任务完成: model={} chars={}", model_name, len(content))
    return {"model": model_name, "content": content}


HANDLER_SPECS = (
    HandlerSpec(
        key="ai_task.prompt",
        label="AI 提示词任务",
        description="按计划通过 Agno Agent 调用服务端配置的 AI 模型，适合生成摘要、提醒或固定提示词结果。",
        params=(
            HandlerParam("prompt", "提示词", "string", True, description="必填，发送给模型的用户消息"),
            HandlerParam("system", "系统提示词", "string", False, description="可选，约束模型角色和输出格式"),
            HandlerParam("model", "模型", "string", False, description="留空使用 OPENAI_MODEL"),
            HandlerParam("timeout", "超时（秒）", "int", False, 60, "1–120 秒", 1, 120),
        ),
    ),
)
