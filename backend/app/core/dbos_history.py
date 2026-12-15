"""DBOS 系统库 workflow 历史清理。"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from dbos import DBOS

from app.config.setting import settings
from app.core.logger import logger

# 只清理已结束状态；PENDING/ENQUEUED/DELAYED/SUSPENDED 永远不清理。
_TERMINAL_STATUSES = ["SUCCESS", "ERROR", "CANCELLED", "MAX_RECOVERY_ATTEMPTS_EXCEEDED"]


def cleanup_dbos_history(
    *,
    retention_days: int | None = None,
    batch_size: int | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    """删除超过保留期的完成态 workflow，返回清理摘要。

    只处理当前 application，避免误删共享系统库中其他应用的数据。
    """
    days = settings.DBOS_HISTORY_RETENTION_DAYS if retention_days is None else retention_days
    size = settings.DBOS_HISTORY_CLEANUP_BATCH_SIZE if batch_size is None else batch_size
    if days < 1:
        raise ValueError("DBOS 历史保留天数必须 >= 1")
    if size < 1 or size > 5000:
        raise ValueError("DBOS 历史清理批大小必须在 1–5000 之间")

    cutoff = datetime.now(UTC) - timedelta(days=days)
    deleted = 0
    listed = 0
    while True:
        workflows = DBOS.list_workflows(
            status=_TERMINAL_STATUSES,
            completed_before=cutoff.isoformat(),
            application_name=settings.DBOS_APPLICATION_NAME,
            limit=size,
            load_input=False,
            load_output=False,
        )
        ids = [workflow.workflow_id for workflow in workflows]
        if not ids:
            break
        listed += len(ids)
        if dry_run:
            break
        DBOS.delete_workflows(ids)
        deleted += len(ids)
        if len(ids) < size:
            break

    result = {
        "application": settings.DBOS_APPLICATION_NAME,
        "retention_days": days,
        "cutoff": cutoff.isoformat(),
        "listed": listed,
        "deleted": deleted,
        "dry_run": dry_run,
    }
    logger.info(
        "DBOS 历史清理完成: app={} retention_days={} listed={} deleted={} dry_run={}",
        result["application"],
        days,
        listed,
        deleted,
        dry_run,
    )
    return result
