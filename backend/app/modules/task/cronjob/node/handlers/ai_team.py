"""流程编排中的 Agno Team 节点。

该 handler 是 async 的，由 orchestration runner 直接 await；
cronjob 调度器仍只支持同步 handler，因此不会误用。
"""

from __future__ import annotations

from typing import Any

from app.core.logger import logger

from .base import HandlerParam, HandlerSpec


async def run(team_code: str, message: str, session_id: str = "") -> dict[str, Any]:
    """用当前编排运行用户的权限执行一个智能团队。"""
    code = str(team_code or "").strip()
    text = str(message or "").strip()
    if not code:
        raise ValueError("team_code 不能为空")
    if not text:
        raise ValueError("message 不能为空")
    from app.core.database import async_db_session
    from app.modules.task.ai.management.context import get_execution_auth
    from app.modules.task.ai.management.service import AiTeamService

    auth = get_execution_auth()
    if auth is None:
        raise RuntimeError("AI 团队节点缺少当前用户上下文，只能从流程编排运行")
    async with async_db_session() as db:
        result = await AiTeamService(auth, db).run_by_code(
            code,
            text,
            session_id or None,
            None,
        )
    logger.info("流程编排 AI 团队完成: team={} chars={}", code, len(result.get("content", "")))
    return result


HANDLER_SPECS = (
    HandlerSpec(
        key="ai_team.run",
        label="AI 智能团队",
        description="调用 AI 智能体中心配置的团队；使用当前流程运行人的权限和工具白名单。",
        params=(
            HandlerParam("team_code", "团队编码", "string", True, description="智能团队编码，如 ops_team"),
            HandlerParam("message", "任务内容", "string", True, description="发送给智能团队的任务"),
            HandlerParam("session_id", "会话ID", "string", False, description="可选，留空自动生成"),
        ),
    ),
)
