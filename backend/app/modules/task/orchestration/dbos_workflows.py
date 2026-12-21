"""DBOS 画布 workflow。

节点级执行放在 DBOS step 中：每个 handler 独立重试/超时，画布遍历本身仍是
workflow。条件判断只依赖画布输入和已 checkpoint 的 step 输出，满足 DBOS 的
确定性要求。
"""

from __future__ import annotations

import asyncio
import inspect
import time
from datetime import UTC, datetime
from typing import Any

from dbos import DBOS
from fastapi.encoders import jsonable_encoder

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.handler_registry import list_handlers, resolve_handler
from app.core.logger import logger
from app.modules.ai.management.context import reset_execution_auth, set_execution_auth
from app.modules.task.orchestration.graph_validation import (
    MAX_NODE_SECONDS,
    GraphValidationError,
    _condition_matches,
    _jsonable,
    _normalize_params,
    _outgoing,
    _path_value,
    validate_graph,
)
from app.modules.task.orchestration.schema import GraphSchema


def _restore_auth(payload: dict[str, Any] | None):
    if not payload:
        return None
    auth = AuthSchema(
        user=CoreUserSchema.model_validate(payload.get("user") or {}),
        permissions=list(payload.get("permissions") or []),
        menu_ids=list(payload.get("menu_ids") or []),
    )
    return set_execution_auth(auth)


def _auth_user_id(auth_payload: dict[str, Any] | None) -> int | None:
    """从工作流输入里取发起人 ID（auth_payload 只带最小用户快照）。"""
    if not isinstance(auth_payload, dict):
        return None
    user = auth_payload.get("user")
    if not isinstance(user, dict):
        return None
    user_id = user.get("id")
    try:
        return int(user_id) if user_id is not None else None
    except (TypeError, ValueError):
        return None


CANVAS_RESULT_EVENT = "canvas_result"
APPROVAL_EVENT = "approval_request"


@DBOS.step()
async def workflow_clock() -> float:
    """可重放的单调时间源：每次调用由 DBOS 记录结果，恢复时不重新取时钟。"""
    return time.time()


@DBOS.step(
    retries_allowed=True,
    max_attempts=3,
    interval_seconds=1,
    backoff_rate=2,
    timeout_seconds=MAX_NODE_SECONDS,
)
async def execute_node(
    handler_key: str,
    params: dict[str, Any],
    auth_payload: dict[str, Any] | None = None,
) -> Any:
    """执行一个 handler；失败由 DBOS 按策略重试。"""
    token = _restore_auth(auth_payload)
    try:
        spec = {item["key"]: item for item in list_handlers(include_async=True, include_scheduled=True)["items"]}.get(handler_key)
        handler = resolve_handler(f"builtin:{handler_key}")
        if handler is None or spec is None:
            raise ValueError(f"处理器不可用：{handler_key}")
        # _normalize_params 只读 node.data.params/默认值，用轻量对象避免把整张图传给 step
        data = type("NodeData", (), {"params": dict(params)})()
        node = type("Node", (), {"data": data})()
        normalized = _normalize_params(node, spec)  # type: ignore[arg-type]
        if inspect.iscoroutinefunction(handler):
            output = await asyncio.wait_for(handler(**normalized), timeout=MAX_NODE_SECONDS)
        else:
            output = await asyncio.wait_for(
                asyncio.to_thread(handler, **normalized),
                timeout=MAX_NODE_SECONDS,
            )
        return _jsonable(output)
    finally:
        if token is not None:
            reset_execution_auth(token)


@DBOS.workflow()
async def execute_canvas(
    graph_data: dict[str, Any],
    auth_payload: dict[str, Any] | None = None,
    run_id: int | None = None,
) -> dict[str, Any]:
    """按画布遍历并逐个调用 DBOS step。"""
    graph = GraphSchema.model_validate(graph_data)
    errors = validate_graph(graph, strict=True)
    if errors:
        raise GraphValidationError(errors)

    workflow_id = DBOS.workflow_id() or ""
    requester_id = _auth_user_id(auth_payload)
    nodes = {node.id: node for node in graph.nodes}
    start = next(node for node in graph.nodes if node.type == "start")
    results: dict[str, dict[str, Any]] = {
        node.id: {
            "id": node.id,
            "label": node.data.label,
            "type": node.type,
            "status": "pending",
            "output": None,
            "error": None,
            "duration_ms": 0,
        }
        for node in graph.nodes
    }
    logs: list[str] = []
    visited: set[str] = set()
    run_started_epoch = await workflow_clock()
    started_at = datetime.fromtimestamp(run_started_epoch, UTC)

    def log_line(message: str) -> None:
        # 日志时间也使用已 checkpoint 的起始时钟，避免恢复时生成不同日志。
        logs.append(f"{started_at.strftime('%H:%M:%S')}  {message}")

    async def visit(node_id: str, last_output: Any) -> None:
        if node_id in visited:
            return
        visited.add(node_id)
        node = nodes[node_id]
        result = results[node_id]

        if node.type == "end":
            result["status"] = "success"
            log_line(f"到达结束节点「{node.data.label}」")
            return

        if node.type == "start":
            result["status"] = "success"
            log_line(f"开始运行「{node.data.label}」")
            for edge in _outgoing(graph.edges, node.id):
                await visit(edge.target, last_output)
            return

        result["status"] = "running"
        log_line(f"执行「{node.data.label}」")
        node_started_epoch = await workflow_clock()
        try:
            if node.type == "approval":
                params = dict(node.data.params or {})
                try:
                    timeout_seconds = int(params.get("timeout_seconds", 3600))
                except (TypeError, ValueError) as exc:
                    raise ValueError("审批超时必须是整数") from exc
                if timeout_seconds < 1 or timeout_seconds > 86400:
                    raise ValueError("审批超时必须在 1–86400 秒之间")
                await DBOS.set_event_async(
                    APPROVAL_EVENT,
                    {
                        "node_id": node.id,
                        "label": node.data.label,
                        "description": node.data.description or "",
                        "timeout_seconds": timeout_seconds,
                    },
                )
                await notify_workflow_approval_pending(
                    workflow_id,
                    run_id,
                    node.id,
                    node.data.label,
                    node.data.description or "",
                    requester_id,
                )
                try:
                    decision = await DBOS.recv_async(
                        topic=f"approval:{node.id}", timeout_seconds=timeout_seconds
                    )
                finally:
                    await DBOS.set_event_async(APPROVAL_EVENT, None)
                result["output"] = decision
                if not isinstance(decision, dict) or not decision.get("approved"):
                    raise RuntimeError("人工审批被拒绝")
                result["status"] = "success"
                log_line(f"「{node.data.label}」审批通过")
                for edge in _outgoing(graph.edges, node.id):
                    await visit(edge.target, decision)
            elif node.type == "condition":
                condition = node.data.condition
                actual = _path_value(last_output, condition.field) if condition else None
                matched = bool(condition and _condition_matches(actual, condition.value, condition.operator))
                result["output"] = {
                    "field": condition.field if condition else None,
                    "actual": _jsonable(actual),
                    "expected": _jsonable(condition.value) if condition else None,
                    "matched": matched,
                }
                result["status"] = "success"
                log_line(f"条件「{node.data.label}」结果：{'是' if matched else '否'}")
                branch = "true" if matched else "false"
                for edge in _outgoing(graph.edges, node.id):
                    if edge.sourceHandle == branch:
                        await visit(edge.target, last_output)
            else:
                key = (node.data.handler or "").strip()
                params = dict(node.data.params or {})
                if key == "orchestration.delay":
                    # 用 DBOS 持久化定时器，而不是在线程池里阻塞 time.sleep。
                    try:
                        seconds = int(params.get("seconds", 1))
                    except (TypeError, ValueError) as exc:
                        raise ValueError("延时的 seconds 必须是整数") from exc
                    if seconds < 0 or seconds > 30:
                        raise ValueError("延时的 seconds 必须在 0–30 之间")
                    await DBOS.sleep_async(seconds)
                    output = {"seconds": seconds}
                else:
                    output = await execute_node(key, params, auth_payload)
                result["output"] = output
                result["status"] = "success"
                log_line(f"「{node.data.label}」执行成功")
                for edge in _outgoing(graph.edges, node.id):
                    await visit(edge.target, output)
        except Exception as exc:  # noqa: BLE001
            result["status"] = "failed"
            result["error"] = str(exc)
            log_line(f"「{node.data.label}」失败：{exc}")
            raise
        finally:
            result["duration_ms"] = max(0, round((await workflow_clock() - node_started_epoch) * 1000))

    error: str | None = None
    try:
        await visit(start.id, None)
        status = "success"
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        error = str(exc)

    for node_id, result in results.items():
        if result["status"] == "pending":
            result["status"] = "skipped"
            if node_id not in visited:
                log_line(f"跳过「{result['label']}」")

    ended_epoch = await workflow_clock()
    ended_at = datetime.fromtimestamp(ended_epoch, UTC)
    encoded = jsonable_encoder(
        {
            "status": status,
            "error": error,
            "nodes": list(results.values()),
            "logs": logs,
            "started_at": started_at,
            "ended_at": ended_at,
            "duration_ms": max(0, round((ended_epoch - run_started_epoch) * 1000)),
        }
    )
    # 业务失败也要让 DBOS 原生 workflow 状态变成 ERROR；结果先写入 event，
    # 供 wait_canvas_run 在同一次调用中取回完整节点结果。
    if status == "failed":
        await DBOS.set_event_async(CANVAS_RESULT_EVENT, encoded)
    if run_id is not None:
        await persist_canvas_run(run_id, encoded)
        await notify_workflow_finished(workflow_id, run_id, requester_id, status, error)
    if status == "failed":
        raise RuntimeError(error or "画布运行失败")
    return encoded


@DBOS.step()
async def cleanup_dbos_history_step(retention_days: int, batch_size: int) -> dict[str, Any]:
    """在可重放 workflow 中执行一次历史清理。"""
    from app.core.dbos_history import cleanup_dbos_history

    return cleanup_dbos_history(retention_days=retention_days, batch_size=batch_size)


@DBOS.workflow()
async def cleanup_dbos_history_workflow(
    scheduled_time: datetime, context: dict[str, Any]
) -> dict[str, Any]:
    """DBOS 每日历史清理入口。"""
    days = int(context.get("retention_days", 30))
    batch_size = int(context.get("batch_size", 500))
    return await cleanup_dbos_history_step(days, batch_size)


def ensure_dbos_history_cleanup_schedule() -> None:
    """注册/更新每日历史清理 schedule。"""
    from app.config.setting import settings

    if settings.DBOS_HISTORY_RETENTION_DAYS < 1:
        try:
            DBOS.delete_schedule("dbos-history-cleanup")
        except Exception as exc:  # noqa: BLE001
            logger.warning("关闭历史清理时移除旧 schedule 失败: {}", exc)
        return
    DBOS.apply_schedules(
        [
            {
                "schedule_name": "dbos-history-cleanup",
                "workflow_fn": cleanup_dbos_history_workflow,
                "schedule": settings.DBOS_HISTORY_CLEANUP_CRON,
                "context": {
                    "retention_days": settings.DBOS_HISTORY_RETENTION_DAYS,
                    "batch_size": settings.DBOS_HISTORY_CLEANUP_BATCH_SIZE,
                },
                "cron_timezone": "Asia/Shanghai",
                "queue_name": settings.DBOS_CANVAS_QUEUE_NAME,
            }
        ]
    )


@DBOS.step()
async def persist_canvas_run(run_id: int, result: dict[str, Any]) -> None:
    """把异步启动的最终结果写回业务运行记录。"""
    from app.core.database import async_db_session
    from app.modules.task.orchestration.model import OrchestrationModel, OrchestrationRunModel

    def _dt(value: Any) -> datetime | None:
        if isinstance(value, datetime):
            return value
        if not value:
            return None
        try:
            return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None

    async with async_db_session() as session, session.begin():
        run = await session.get(OrchestrationRunModel, run_id)
        if run is None or run.status == "cancelled":
            return
        run.status = str(result["status"])
        run.node_results = result["nodes"]
        run.logs = result["logs"]
        run.error = result.get("error")
        run.started_at = _dt(result.get("started_at"))
        run.ended_at = _dt(result.get("ended_at"))
        run.duration_ms = result.get("duration_ms")
        orchestration = await session.get(OrchestrationModel, run.orchestration_id)
        if orchestration is not None:
            orchestration.last_run_id = run.id
            orchestration.last_run_status = run.status
            orchestration.last_run_at = run.ended_at


async def _create_workflow_approval_messages(
    workflow_id: str,
    run_id: int,
    node_id: str,
    node_label: str | None,
    description: str | None,
    requester_id: int | None,
) -> int:
    """给拥有审批权限的启用用户写站内待审批消息（幂等）。"""
    from app.core.database import async_db_session
    from app.modules.system.message.service import MessageService
    from app.modules.task.orchestration.model import OrchestrationRunModel

    async with async_db_session() as session, session.begin():
        run = await session.get(OrchestrationRunModel, run_id)
        if run is None:
            return 0
        recipients = await MessageService.permission_recipient_ids(session, "module_task:workflow:approve")
        if not recipients:
            return 0
        label = node_label or "人工审批"
        content = f"流程「{run.orchestration_name}」的「{label}」正在等待审批。"
        if description:
            content = f"{content}\n{description}"
        return await MessageService.create_messages(
            session,
            recipients,
            title=f"待审批：{label}",
            content=content,
            message_type="workflow_approval",
            biz_type="workflow_approval",
            biz_id=f"{workflow_id}:{node_id}",
            link="/task/workflow",
            dedupe_key=f"workflow_approval_pending:{run_id}:{node_id}",
        )


@DBOS.step()
async def notify_workflow_approval_pending(
    workflow_id: str,
    run_id: int | None,
    node_id: str,
    node_label: str | None,
    description: str | None,
    requester_id: int | None,
) -> None:
    """DBOS step：通知有审批权限的用户。任何异常只记录，不影响流程运行。"""
    if run_id is None or not workflow_id:
        return
    try:
        await _create_workflow_approval_messages(workflow_id, run_id, node_id, node_label, description, requester_id)
    except Exception as exc:  # noqa: BLE001
        logger.warning("流程待审批站内消息通知失败（不影响流程）: {}", exc)


async def _create_workflow_result_message(
    workflow_id: str,
    run_id: int,
    requester_id: int | None,
    status: str,
    error: str | None,
) -> int:
    """给流程发起人写一条运行结果站内消息（失败也发，超时/拒绝会体现在 error）。"""
    if requester_id is None:
        return 0
    from app.core.database import async_db_session
    from app.modules.system.message.service import MessageService
    from app.modules.task.orchestration.model import OrchestrationRunModel

    async with async_db_session() as session, session.begin():
        run = await session.get(OrchestrationRunModel, run_id)
        if run is None:
            return 0
        if status == "success":
            title = "流程运行成功"
            content = f"流程「{run.orchestration_name}」已运行完成。"
        else:
            title = "流程运行失败"
            content = f"流程「{run.orchestration_name}」运行失败：{error or '未知错误'}"
        return await MessageService.create_messages(
            session,
            [requester_id],
            title=title,
            content=content,
            message_type="workflow_result",
            biz_type="workflow_run",
            biz_id=workflow_id,
            link="/task/workflow",
            dedupe_key=f"workflow_run_finished:{run_id}",
        )


@DBOS.step()
async def notify_workflow_finished(
    workflow_id: str,
    run_id: int | None,
    requester_id: int | None,
    status: str,
    error: str | None,
) -> None:
    """DBOS step：通知流程发起人本次运行结果。"""
    if run_id is None or requester_id is None:
        return
    try:
        await _create_workflow_result_message(workflow_id, run_id, requester_id, status, error)
    except Exception as exc:  # noqa: BLE001
        logger.warning("流程结果站内消息通知失败（不影响流程）: {}", exc)


@DBOS.workflow()
async def scheduled_canvas(scheduled_time: datetime, context: dict[str, Any]) -> dict[str, Any]:
    """DBOS 定时入口；签名必须是 (scheduled_time, context)。"""
    graph = context.get("graph") if isinstance(context, dict) and "graph" in context else context
    auth_payload = context.get("auth") if isinstance(context, dict) else None
    return await execute_canvas(graph, auth_payload)


def dbos_workflow_status(workflow_id: str) -> dict[str, Any] | None:
    """读取 DBOS 原生 workflow 状态和 step 列表（供 API 查询）。"""
    status = DBOS.get_workflow_status(workflow_id)
    if status is None:
        return None
    raw_steps = DBOS.list_workflow_steps(workflow_id)
    steps = []
    for step in raw_steps:
        steps.append(
            {
                "function_id": step.get("function_id"),
                "function_name": step.get("function_name"),
                "output": jsonable_encoder(step.get("output")),
                "error": str(step["error"]) if step.get("error") else None,
                "child_workflow_id": step.get("child_workflow_id"),
                "started_at_epoch_ms": step.get("started_at_epoch_ms"),
                "completed_at_epoch_ms": step.get("completed_at_epoch_ms"),
            }
        )
    value = status.status
    return {
        "workflow_id": status.workflow_id,
        "status": value.value if hasattr(value, "value") else str(value),
        "name": status.name,
        "queue_name": status.queue_name,
        "app_version": status.app_version,
        "created_at_epoch_ms": status.created_at,
        "updated_at_epoch_ms": status.updated_at,
        "completed_at_epoch_ms": status.completed_at,
        "error": str(status.error) if status.error else None,
        "steps": steps,
    }


def cancel_dbos_workflow(workflow_id: str) -> None:
    """取消一个 DBOS workflow。"""
    DBOS.cancel_workflow(workflow_id)


def dbos_approval_request(workflow_id: str) -> dict[str, Any] | None:
    """读取当前等待中的人工审批请求。"""
    try:
        data = DBOS.get_event(workflow_id, APPROVAL_EVENT, timeout_seconds=0)
    except Exception:
        return None
    return data if isinstance(data, dict) else None


def send_approval_signal(
    workflow_id: str,
    node_id: str,
    approved: bool,
    comment: str | None = None,
    operator: str | None = None,
) -> None:
    """向等待中的人工审批节点发送 DBOS Signal。"""
    DBOS.send(
        workflow_id,
        {"approved": bool(approved), "comment": comment, "operator": operator},
        topic=f"approval:{node_id}",
    )


def start_canvas_run(
    graph_data: dict[str, Any],
    auth_payload: dict[str, Any] | None = None,
    run_id: int | None = None,
) -> str:
    """异步启动一次画布，返回 DBOS workflow ID。

    通过数据库队列启动，由 DBOS 负责全局/单进程并发限制。
    """
    from app.config.setting import settings

    if settings.DBOS_CANVAS_QUEUE_NAME and settings.DBOS_CANVAS_QUEUE_NAME.strip():
        handle = DBOS.enqueue_workflow(
            settings.DBOS_CANVAS_QUEUE_NAME, execute_canvas, graph_data, auth_payload, run_id
        )
    else:
        handle = DBOS.start_workflow(execute_canvas, graph_data, auth_payload, run_id)
    return str(handle.workflow_id)


def wait_canvas_run(workflow_id: str) -> dict[str, Any]:
    """等待一次画布完成；失败时取回 DBOS event 中的业务结果。"""
    handle = DBOS.retrieve_workflow(workflow_id)
    try:
        return handle.get_result()
    except Exception as exc:
        # workflow 因业务节点失败而抛出；完整节点结果在 event 中，不能只保存一个异常字符串。
        try:
            return DBOS.get_event(workflow_id, CANVAS_RESULT_EVENT, timeout_seconds=1)
        except Exception:
            raise exc


def create_canvas_schedule(*, schedule_name: str, cron: str, graph_data: dict[str, Any]) -> None:
    """为画布创建 cron 调度；同一 schedule_name 已存在时会抛错。"""
    from app.config.setting import settings

    DBOS.create_schedule(
        schedule_name=schedule_name,
        workflow_fn=scheduled_canvas,
        schedule=cron,
        context={"graph": graph_data},
        queue_name=settings.DBOS_CANVAS_QUEUE_NAME,
    )


@DBOS.step(
    retries_allowed=True,
    max_attempts=3,
    interval_seconds=1,
    backoff_rate=2,
    timeout_seconds=MAX_NODE_SECONDS,
)
async def execute_scheduled_node(
    func: str,
    args: list[Any],
    kwargs: dict[str, Any],
) -> Any:
    """执行一个定时任务的 builtin handler。"""
    key = func.removeprefix("builtin:").strip()
    handler = resolve_handler(f"builtin:{key}")
    if handler is None:
        raise ValueError(f"处理器不可用：{func}")
    if inspect.iscoroutinefunction(handler):
        output = await asyncio.wait_for(handler(*args, **kwargs), timeout=MAX_NODE_SECONDS)
    else:
        output = await asyncio.wait_for(
            asyncio.to_thread(handler, *args, **kwargs),
            timeout=MAX_NODE_SECONDS,
        )
    return _jsonable(output)


@DBOS.step()
async def record_scheduled_node_run(
    node_id: int,
    status: int,
    result: Any = None,
    error: str | None = None,
    trigger_type: str = "cron",
) -> None:
    """把定时任务执行结果写入现有 task_corn_job 表。"""
    import json

    from app.core.database import async_db_session
    from app.modules.task.cronjob.job.model import JobModel

    async with async_db_session() as session, session.begin():
        session.add(
            JobModel(
                job_id=str(node_id),
                job_name=None,
                trigger_type=trigger_type if trigger_type in {"cron", "manual"} else "cron",
                status=status,
                result=json.dumps(result, ensure_ascii=False, default=str) if result is not None else None,
                error=error,
            )
        )


@DBOS.workflow()
async def scheduled_node(scheduled_time: datetime, context: dict[str, Any]) -> Any:
    """DBOS 定时节点入口。"""
    node_id = int(context["node_id"])
    func = str(context["func"])
    args = list(context.get("args") or [])
    kwargs = dict(context.get("kwargs") or {})
    trigger_type = str(context.get("trigger_type") or "cron")
    try:
        output = await execute_scheduled_node(func, args, kwargs)
        await record_scheduled_node_run(node_id, 2, output, None, trigger_type)
        return output
    except Exception as exc:  # noqa: BLE001
        await record_scheduled_node_run(node_id, 3, None, str(exc), trigger_type)
        raise
