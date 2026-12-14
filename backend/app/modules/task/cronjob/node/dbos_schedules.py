"""把 task_cornjob_node 的 cron 定义同步到 DBOS schedule。

当前只同步 cron + builtin handler；interval/date 需要另外的 durable 方案，
不会在这里静默降级成错误语义。
"""

from __future__ import annotations

import json

from dbos import DBOS

from app.core.logger import logger
from app.modules.task.orchestration.dbos_workflows import scheduled_node

from .model import NodeModel


def schedule_name(node_id: int) -> str:
    return f"node-{node_id}"


def _context(node: NodeModel) -> dict:
    args = [arg.strip() for arg in str(node.args or "").split(",") if arg.strip()]
    kwargs = json.loads(node.kwargs) if (node.kwargs or "").strip() else {}
    if not isinstance(kwargs, dict):
        raise ValueError("关键字参数必须是 JSON 对象")
    return {
        "node_id": node.id,
        "func": node.func,
        "args": args,
        "kwargs": kwargs,
    }


def sync_node_schedule(node: NodeModel) -> bool:
    """创建/更新一个节点的 DBOS schedule；返回是否实际注册。

    停用、无 trigger、无 func 时删除 schedule。
    """
    name = schedule_name(int(node.id))
    if node.status == 1 or not node.trigger or not (node.func or "").strip():
        try:
            DBOS.delete_schedule(name)
        except Exception:  # noqa: BLE001
            pass
        return False
    if node.trigger != "cron":
        raise ValueError("DBOS schedule 当前只支持 cron；interval/date 尚未迁移")
    if not (node.func or "").startswith("builtin:"):
        raise ValueError("DBOS schedule 当前只支持 builtin:<handler>")
    cron = (node.trigger_args or "").strip()
    if not cron:
        raise ValueError("cron 表达式不能为空")
    from app.config.setting import settings

    DBOS.apply_schedules(
        [
            {
                "schedule_name": name,
                "workflow_fn": scheduled_node,
                "schedule": cron,
                "context": _context(node),
                "cron_timezone": "Asia/Shanghai",
                "queue_name": settings.DBOS_CANVAS_QUEUE_NAME,
            }
        ]
    )
    logger.info("DBOS schedule 已同步: node={} cron={}", node.id, cron)
    return True


def delete_node_schedule(node_id: int) -> None:
    try:
        DBOS.delete_schedule(schedule_name(node_id))
    except Exception:  # noqa: BLE001
        pass


async def sync_all_node_schedules() -> int:
    """启动时全量对齐；返回成功同步数量。"""
    from sqlalchemy import false, select

    from app.core.database import async_db_session

    try:
        async with async_db_session() as session:
            nodes = (
                await session.execute(select(NodeModel).where(NodeModel.is_deleted == false()))
            ).scalars().all()
    except Exception as exc:  # noqa: BLE001
        # 生命周期单测/半初始化环境可能还没有 task_cornjob_node；不阻断应用启动。
        logger.warning("DBOS schedule 全量同步跳过（节点表不可用）: {}", exc)
        return 0
    count = 0
    for node in nodes:
        if node.status == 0 and node.trigger and node.trigger != "cron":
            logger.warning("DBOS 调度跳过非 cron 节点: node={} trigger={}", node.id, node.trigger)
            continue
        try:
            if sync_node_schedule(node):
                count += 1
        except Exception as exc:  # noqa: BLE001
            logger.error("DBOS schedule 同步失败: node={} error={}", node.id, exc)
    return count
