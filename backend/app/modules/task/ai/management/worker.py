"""把同步调度器任务安全地提交回主应用事件循环。"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any

_loop: asyncio.AbstractEventLoop | None = None
_redis: Any | None = None


def set_main_loop(loop: asyncio.AbstractEventLoop) -> None:
    global _loop
    _loop = loop


def get_main_loop() -> asyncio.AbstractEventLoop | None:
    return _loop


def set_main_redis(redis: Any) -> None:
    global _redis
    _redis = redis


def get_main_redis() -> Any | None:
    return _redis


def run_in_main_loop(coro: Coroutine[Any, Any, Any], timeout: float = 180.0) -> Any:
    """在应用主循环执行协程；调用方是 APScheduler 线程。"""
    loop = get_main_loop()
    if loop is None or loop.is_closed():
        raise RuntimeError("AI 调度任务缺少主事件循环，服务可能尚未完成启动")
    future = asyncio.run_coroutine_threadsafe(coro, loop)
    return future.result(timeout=timeout)
