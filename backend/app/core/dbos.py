"""DBOS 进程内运行时。

DBOS 是库而不是独立服务：workflow/step/队列/调度状态全部落在 PostgreSQL，
FastAPI 进程启动时调用 ``DBOS.launch()`` 即可，不需要额外的控制面。
"""

from __future__ import annotations

from app.common.enums import EnvironmentEnum
from app.config.path_conf import BASE_DIR
from app.config.setting import settings
from app.core.logger import logger

_started = False


def _prepare_dbos_launch() -> None:
    """创建 DBOS 实例并导入 workflow 定义（装饰器需在 launch 前完成注册）。"""
    system_database_url = settings.DBOS_SYSTEM_DATABASE_URL
    if not system_database_url:
        if settings.ENVIRONMENT == EnvironmentEnum.PROD:
            raise RuntimeError("生产环境必须配置 DBOS_SYSTEM_DATABASE_URL")
        path = BASE_DIR / "logs" / "dbos_system.sqlite"
        path.parent.mkdir(parents=True, exist_ok=True)
        system_database_url = f"sqlite:///{path}"

    from dbos import DBOS

    DBOS(
        config={
            "name": settings.DBOS_APPLICATION_NAME,
            "application_version": settings.DBOS_APP_VERSION or settings.VERSION,
            "system_database_url": system_database_url,
            "dbos_system_schema": settings.DBOS_SYSTEM_SCHEMA,
        }
    )

    # workflow/step 装饰器必须在 launch 前导入并完成注册。
    from app.modules.task.orchestration import dbos_workflows  # noqa: F401


def _register_queue_kwargs() -> dict[str, int]:
    return {
        "worker_concurrency": max(1, settings.DBOS_CANVAS_WORKER_CONCURRENCY),
        "global_concurrency": max(1, settings.DBOS_CANVAS_GLOBAL_CONCURRENCY),
    }


def _log_queue_registered() -> None:
    logger.info(
        "✅ DBOS 队列已注册: name={} worker={} global={}",
        settings.DBOS_CANVAS_QUEUE_NAME,
        settings.DBOS_CANVAS_WORKER_CONCURRENCY,
        settings.DBOS_CANVAS_GLOBAL_CONCURRENCY,
    )


def _sync_history_cleanup_schedule() -> None:
    try:
        from app.modules.task.orchestration.dbos_workflows import ensure_dbos_history_cleanup_schedule

        ensure_dbos_history_cleanup_schedule()
        logger.info(
            "✅ DBOS 历史清理 schedule 已同步: days={} cron={}",
            settings.DBOS_HISTORY_RETENTION_DAYS,
            settings.DBOS_HISTORY_CLEANUP_CRON,
        )
    except Exception:
        logger.exception("DBOS 历史清理 schedule 同步失败")


def start_dbos() -> bool:
    """启动进程内 DBOS（同步入口，供脚本/测试使用）。

    FastAPI 服务必须在主事件循环内用 ``start_dbos_async`` 启动：DBOS 只有在
    launch 时处于运行中的事件循环，才会把队列 workflow 提交到该循环；否则会
    使用自己的后台线程循环，与请求共用 asyncpg 连接池时会触发 cross-loop 错误。
    """
    global _started
    if _started:
        return True
    _prepare_dbos_launch()

    from dbos import DBOS

    DBOS.launch()

    # 数据库队列：限制画布/定时 workflow 的并发，避免占满进程和 Postgres。
    try:
        DBOS.register_queue(
            settings.DBOS_CANVAS_QUEUE_NAME,
            **_register_queue_kwargs(),
        )
        _log_queue_registered()
    except Exception:
        logger.exception("DBOS 队列注册失败，workflow 将退回默认执行队列")

    _sync_history_cleanup_schedule()

    _started = True
    logger.info("✅ DBOS 已启动（进程内 workflow/调度）")
    return True


async def start_dbos_async() -> bool:
    """在主事件循环内启动 DBOS，让队列 workflow 共用 FastAPI 的事件循环。"""
    global _started
    if _started:
        return True
    _prepare_dbos_launch()

    from dbos import DBOS

    DBOS.launch()

    try:
        await DBOS.register_queue_async(settings.DBOS_CANVAS_QUEUE_NAME, **_register_queue_kwargs())
        _log_queue_registered()
    except Exception:
        logger.exception("DBOS 队列注册失败，workflow 将退回默认执行队列")

    _sync_history_cleanup_schedule()

    _started = True
    logger.info("✅ DBOS 已启动（进程内 workflow/调度）")
    return True


def stop_dbos() -> None:
    """关闭 DBOS 后台线程；未启动时无操作。"""
    global _started
    if not _started:
        return
    from dbos import DBOS

    DBOS.destroy()
    _started = False
    logger.info("✅ DBOS 已关闭")
