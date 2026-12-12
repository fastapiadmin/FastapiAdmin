"""请求级并发限制。"""

from typing import Annotated

from fastapi import Depends

from app.config.setting import settings


async def _ai_chat_slot() -> None:
    """仅作为 FastAPI 依赖并发限制的挂载点。"""


AI_CHAT_CONCURRENCY = Annotated[
    None,
    Depends(_ai_chat_slot, max_concurrency=max(1, settings.AI_CHAT_MAX_CONCURRENCY)),
]
