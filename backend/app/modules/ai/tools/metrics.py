"""AI 受控数据分析语义层：白名单指标 + 服务端聚合取数。

设计要点：
- 模型只能选「指标编码 + 统计窗口（days）」，不能拼 SQL，也不能指定任意表/列；
- 每个指标声明所需接口权限；查询时按当前用户权限逐项判定（无权限不可见、不可查）；
- 通过业务 Service 统计，沿用业务数据范围、列权限与软删除过滤；
- 只返回聚合结果（计数/分布），不返回明细行；
- 系统级指标（在线/登录概览、任务日志）本身没有 data_scope 维度，返回时注明 scope。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema

_MAX_DAYS = 90

_JOB_STATUS = {0: "待执行", 1: "执行中", 2: "成功", 3: "失败", 4: "超时", 5: "已取消"}


@dataclass(frozen=True)
class MetricSpec:
    """一个白名单指标：编码、说明、所需接口权限与服务端取数函数。"""

    code: str
    title: str
    description: str
    permission: str
    run: Callable[[AuthSchema, AsyncSession, int, Any], Awaitable[dict[str, Any]]]


def _allowed(auth: AuthSchema, permission: str) -> bool:
    user = getattr(auth, "user", None)
    if getattr(user, "is_superuser", False):
        return True
    return permission in (getattr(auth, "permissions", None) or [])


def _clamp_days(days: int) -> int:
    try:
        value = int(days)
    except (TypeError, ValueError):
        value = 7
    return max(1, min(value, _MAX_DAYS))


def _window(days: int) -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    return now - timedelta(days=days), now


async def _ticket_status(auth: AuthSchema, db: AsyncSession, days: int, redis: Any) -> dict[str, Any]:
    """工单状态分布：走 CRUD count，继承工单模块的 data_scope 数据权限。"""
    from app.modules.system.ticket.service import TicketService

    service = TicketService(auth, db)
    stats = await service.stats()
    closed = await service.closed_count()
    return {
        "scope": "按当前用户数据权限（data_scope）过滤",
        "counts": [
            {"status": "待处理", "count": stats.pending},
            {"status": "处理中", "count": stats.processing},
            {"status": "已完成", "count": stats.done},
            {"status": "已关闭", "count": closed},
        ],
        "total": stats.pending + stats.processing + stats.done + closed,
    }


async def _user_summary(auth: AuthSchema, db: AsyncSession, days: int, redis: Any) -> dict[str, Any]:
    """用户概况：无列权限的统计项不查询、不返回。"""
    from app.modules.system.user.service import UserService

    return {
        "scope": "按当前用户数据权限（data_scope）与列权限过滤，缺失统计项不代表零",
        **await UserService(auth, db).summary_counts(*_window(days)),
    }


async def _login_overview(auth: AuthSchema, db: AsyncSession, days: int, redis: Any) -> dict[str, Any]:
    """在线与登录概览：复用 OnlineService.get_overview（系统级统计）。"""
    if redis is None:
        raise RuntimeError("Redis 不可用")
    from app.modules.monitor.online.service import OnlineService

    data = await OnlineService.get_overview(db, redis)
    return {
        "scope": "系统级全局统计（无 data_scope 维度，仅受接口权限约束）",
        "data": data.model_dump(),
    }


async def _job_status(auth: AuthSchema, db: AsyncSession, days: int, redis: Any) -> dict[str, Any]:
    """按状态分组查询，缺失状态补零。"""
    from app.modules.task.cronjob.job.service import JobService

    grouped = await JobService(auth, db).status_counts(*_window(days))
    counts: list[dict[str, Any]] = []
    total = 0
    for value, label in _JOB_STATUS.items():
        count = grouped.get(value, 0)
        counts.append({"status": label, "count": count})
        total += count
    return {
        "scope": "任务日志无 data_scope 字段，仅受接口权限约束",
        "counts": counts,
        "total": total,
    }


_METRIC_SPECS: tuple[MetricSpec, ...] = (
    MetricSpec(
        code="ticket_status",
        title="工单状态分布",
        description="各状态工单数量（待处理/处理中/已完成/已关闭），全量快照，不受 days 影响",
        permission="module_system:ticket:query",
        run=_ticket_status,
    ),
    MetricSpec(
        code="user_summary",
        title="用户概况",
        description="用户总数、启用/停用数、统计窗口内新增数（days 生效）",
        permission="module_system:user:query",
        run=_user_summary,
    ),
    MetricSpec(
        code="login_overview",
        title="在线与登录概览",
        description="在线会话/在线用户、今日登录、今日失败、近 7 天新增用户（系统级，days 不生效）",
        permission="module_monitor:online:query",
        run=_login_overview,
    ),
    MetricSpec(
        code="job_status",
        title="任务执行日志状态分布",
        description="统计窗口内任务执行日志按状态（待执行/执行中/成功/失败/超时/已取消）计数（days 生效）",
        permission="module_task:cronjob:job:query",
        run=_job_status,
    ),
)

METRICS: dict[str, MetricSpec] = {spec.code: spec for spec in _METRIC_SPECS}


def available_metrics(auth: AuthSchema) -> list[dict[str, str]]:
    """当前用户有权使用的指标清单（不含未授权指标）。"""
    return [{"code": spec.code, "title": spec.title, "description": spec.description} for spec in _METRIC_SPECS if _allowed(auth, spec.permission)]


def metric_permission(auth: AuthSchema, code: str) -> str | None:
    """返回指标所需权限；未知指标返回 None。"""
    spec = METRICS.get(code)
    return spec.permission if spec else None


async def run_metric(
    auth: AuthSchema,
    db: AsyncSession,
    redis: Any,
    code: str,
    days: int = 7,
) -> dict[str, Any]:
    """执行一个白名单指标，返回聚合结果；无权限或未知指标抛错。"""
    spec = METRICS.get(code)
    if spec is None:
        raise ValueError(f"未知指标: {code}")
    if not _allowed(auth, spec.permission):
        raise PermissionError(f"无权查看指标: {code}")
    window = _clamp_days(days)
    result = await spec.run(auth, db, window, redis)
    return {"metric": spec.code, "title": spec.title, "days": window, **result}
