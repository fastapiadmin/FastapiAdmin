"""Agno Tracing 初始化。"""

from __future__ import annotations

from app.config.setting import settings
from app.core.logger import logger


def setup_agno_tracing() -> None:
    """启用 Agno 的 OTel -> Agno DB span exporter；失败只告警。"""
    if not settings.AI_ENABLE_TRACING:
        logger.info("Agno Tracing 已关闭")
        return
    try:
        from agno.tracing import setup_tracing

        from app.modules.task.ai.chat.crud import _get_agno_db

        setup_tracing(db=_get_agno_db(), batch_processing=False)
        logger.info("✅ Agno Tracing 初始化完成")
    except Exception as exc:
        logger.warning("Agno Tracing 初始化失败（不影响聊天）: {}", exc)
