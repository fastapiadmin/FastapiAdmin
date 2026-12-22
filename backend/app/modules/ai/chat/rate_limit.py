"""AI 对话用户级限流。

按用户固定窗口计数（分钟 + 自然日），限制单个账号滥用模型额度。
Redis 不可用时与登录限流保持一致：记录日志并放行，避免认证后的主流程被拖垮。
"""

from time import time

from redis.asyncio import Redis

from app.common.enums import RET
from app.config.setting import settings
from app.core.exceptions import CustomException
from app.core.logger import logger


def _limit_keys(user_id: int) -> tuple[str, str]:
    now = int(time())
    return (
        f"ai_chat_rate_limit:{user_id}:minute:{now // 60}",
        f"ai_chat_rate_limit:{user_id}:day:{now // 86400}",
    )


def _token_quota_key(user_id: int) -> str:
    return f"ai_chat_token_quota:{user_id}:day:{int(time()) // 86400}"


async def check_ai_chat_rate_limit(redis: Redis, user_id: int) -> None:
    """检查并累计当前用户的 AI 对话请求次数。"""
    minute_limit = settings.AI_CHAT_RATE_LIMIT_PER_MINUTE
    day_limit = settings.AI_CHAT_RATE_LIMIT_PER_DAY
    if minute_limit <= 0 and day_limit <= 0:
        return

    minute_key, day_key = _limit_keys(user_id)
    try:
        if minute_limit > 0:
            minute_count = await redis.incr(minute_key)
            if minute_count == 1:
                await redis.expire(minute_key, 60)
            if minute_count > minute_limit:
                raise CustomException(msg="AI 对话请求过于频繁，请稍后再试", code=RET.TOO_MANY_REQUESTS.code)
        if day_limit > 0:
            day_count = await redis.incr(day_key)
            if day_count == 1:
                await redis.expire(day_key, 86400)
            if day_count > day_limit:
                raise CustomException(msg="今日 AI 对话请求次数已达上限，请明天再试", code=RET.TOO_MANY_REQUESTS.code)
    except CustomException:
        raise
    except Exception as exc:
        logger.warning("AI 对话限流检查异常（已放行）: {}", exc)


async def get_ai_chat_token_usage(redis: Redis, user_id: int) -> int:
    """读取当前用户今日已累计的 AI 对话 Token 用量。"""
    try:
        raw = await redis.get(_token_quota_key(user_id))
    except Exception as exc:
        logger.warning("AI 对话 Token 用量读取异常: {}", exc)
        return 0
    try:
        return max(int(raw or 0), 0)
    except (TypeError, ValueError):
        return 0


async def check_ai_chat_token_quota(redis: Redis, user_id: int) -> None:
    """检查当前用户今日的 Token 配额；已用完时拒绝继续对话。"""
    quota = settings.AI_CHAT_TOKEN_QUOTA_PER_DAY
    if quota <= 0:
        return
    try:
        raw = await redis.get(_token_quota_key(user_id))
        used = int(raw or 0)
    except Exception as exc:
        logger.warning("AI 对话 Token 配额检查异常（已放行）: {}", exc)
        return
    if used >= quota:
        raise CustomException(msg="今日 AI 对话 Token 用量已达上限，请明天再试", code=RET.TOO_MANY_REQUESTS.code)


async def record_ai_chat_token_usage(redis: Redis, user_id: int, total_tokens: int) -> None:
    """把一轮对话的 Token 用量累计到用户当日配额中。"""
    if settings.AI_CHAT_TOKEN_QUOTA_PER_DAY <= 0:
        return
    try:
        tokens = max(int(total_tokens or 0), 0)
    except (TypeError, ValueError):
        return
    if tokens <= 0:
        return
    key = _token_quota_key(user_id)
    try:
        await redis.incrby(key, tokens)
        await redis.expire(key, 86400)
    except Exception as exc:
        logger.warning("AI 对话 Token 用量记录异常: {}", exc)
