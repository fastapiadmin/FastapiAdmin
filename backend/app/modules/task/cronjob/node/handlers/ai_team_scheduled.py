"""定时任务中的 AI 智能团队节点（同步 handler → 主事件循环）。"""

from __future__ import annotations

from typing import Any

from app.core.logger import logger

from .base import HandlerParam, HandlerSpec


def run(
    team_code: str,
    message: str,
    user_id: int,
    session_id: str = "",
    timeout: int = 180,
) -> dict[str, Any]:
    """按任务执行人身份运行团队；必须显式提供 user_id。"""
    code = str(team_code or "").strip()
    text = str(message or "").strip()
    if not code:
        raise ValueError("team_code 不能为空")
    if not text:
        raise ValueError("message 不能为空")
    from app.core.database import async_db_session
    from app.modules.task.ai.management.auth import load_auth_for_user
    from app.modules.task.ai.management.service import AiTeamService
    from app.modules.task.ai.management.worker import get_main_redis, run_in_main_loop

    async def job() -> dict[str, Any]:
        auth = await load_auth_for_user(int(user_id))
        async with async_db_session() as db:
            return await AiTeamService(auth, db).run_by_code(
                code, text, session_id or None, get_main_redis()
            )

    result = run_in_main_loop(job(), timeout=max(10, min(int(timeout or 180), 300)))
    logger.info("定时 AI 团队任务完成: team={} user={}", code, user_id)
    return result


HANDLER_SPECS = (
    HandlerSpec(
        key="ai_team_scheduled.run",
        label="AI 智能团队（定时）",
        description="按任务执行人身份运行智能团队；仅用于 APScheduler，不会绕过用户权限。",
        params=(
            HandlerParam("team_code", "团队编码", "string", True, description="智能团队编码"),
            HandlerParam("message", "任务内容", "string", True, description="发送给团队的任务"),
            HandlerParam("user_id", "执行人ID", "int", True, description="任务执行人的用户ID，不能为空"),
            HandlerParam("session_id", "会话ID", "string", False, description="可选，留空自动生成"),
            HandlerParam("timeout", "超时（秒）", "int", False, 180, "10–300 秒", 10, 300),
        ),
    ),
)
