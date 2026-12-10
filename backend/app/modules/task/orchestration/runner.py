"""任务编排校验与执行引擎。

画布保存时只做结构校验；运行前做严格校验（开始/结束、处理器、参数、可达性），
然后按 DAG 递归执行。条件节点使用 sourceHandle=true/false 选择分支。
"""

from __future__ import annotations

import asyncio
import inspect
import json
import time
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.core.ap_scheduler import SchedulerUtil
from app.core.logger import logger

from .schema import GraphNodeSchema, GraphSchema

MAX_NODE_SECONDS = 65


class GraphValidationError(ValueError):
    """图校验失败，携带人类可读的逐条错误。"""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("；".join(errors))


def _spec_map() -> dict[str, dict[str, Any]]:
    payload = SchedulerUtil.list_builtin_handlers(include_async=True, include_scheduled=False)
    return {item["key"]: item for item in payload.get("items", [])}


def _path_value(data: Any, path: str) -> Any:
    current = data
    for part in path.split("."):
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list) and part.isdigit():
            index = int(part)
            current = current[index] if 0 <= index < len(current) else None
        else:
            return None
    return current


def _coerce(value: Any) -> Any:
    if isinstance(value, bool) or value is None:
        return value
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        text = value.strip()
        if text.lower() in {"true", "false"}:
            return text.lower() == "true"
        try:
            return int(text)
        except ValueError:
            try:
                return float(text)
            except ValueError:
                return value
    return value


def _condition_matches(actual: Any, expected: Any, operator: str) -> bool:
    left = _coerce(actual)
    right = _coerce(expected)
    if operator == "eq":
        return left == right
    if operator == "ne":
        return left != right
    if operator == "contains":
        if isinstance(left, str):
            return str(right) in left
        if isinstance(left, (list, tuple, set, dict)):
            return right in left
        return False
    try:
        left_num = float(left)
        right_num = float(right)
    except (TypeError, ValueError):
        return False
    if operator == "gt":
        return left_num > right_num
    if operator == "gte":
        return left_num >= right_num
    if operator == "lt":
        return left_num < right_num
    if operator == "lte":
        return left_num <= right_num
    return False


def _outgoing(edges: list, node_id: str) -> list:
    return [edge for edge in edges if edge.source == node_id]


def _detect_cycle(graph: GraphSchema) -> list[str]:
    adjacency: dict[str, list[str]] = defaultdict(list)
    for edge in graph.edges:
        adjacency[edge.source].append(edge.target)
    color: dict[str, int] = {}

    def visit(node_id: str) -> bool:
        color[node_id] = 1
        for target in adjacency.get(node_id, []):
            if color.get(target) == 1:
                return True
            if color.get(target, 0) == 0 and visit(target):
                return True
        color[node_id] = 2
        return False

    return ["存在环：编排必须是有向无环图"] if any(
        color.get(node.id, 0) == 0 and visit(node.id) for node in graph.nodes
    ) else []


def _reachable(graph: GraphSchema, start: str) -> set[str]:
    adjacency: dict[str, list[str]] = defaultdict(list)
    for edge in graph.edges:
        adjacency[edge.source].append(edge.target)
    seen: set[str] = set()
    stack = [start]
    while stack:
        current = stack.pop()
        if current in seen:
            continue
        seen.add(current)
        stack.extend(adjacency.get(current, []))
    return seen


def _normalize_params(node: GraphNodeSchema, spec: dict[str, Any] | None) -> dict[str, Any]:
    params = dict(node.data.params or {})
    definitions = (spec or {}).get("params", []) or []
    for definition in definitions:
        name = definition["name"]
        if name not in params and definition.get("default") is not None:
            params[name] = definition["default"]
        if name not in params:
            continue
        value = params[name]
        kind = definition.get("type", "string")
        if kind == "json" and isinstance(value, str) and value.strip():
            try:
                params[name] = json.loads(value)
            except json.JSONDecodeError:
                pass
        elif kind == "int" and isinstance(value, str):
            params[name] = int(value)
        elif kind == "float" and isinstance(value, str):
            params[name] = float(value)
        elif kind == "bool" and isinstance(value, str):
            params[name] = value.strip().lower() in {"1", "true", "yes"}
    return params


def validate_graph(graph: GraphSchema, *, strict: bool) -> list[str]:
    """校验画布；strict=False 用于保存草稿，strict=True 用于运行。"""
    errors: list[str] = []
    node_ids = [node.id for node in graph.nodes]
    if len(node_ids) != len(set(node_ids)):
        errors.append("节点 ID 重复")
    edge_ids = [edge.id for edge in graph.edges]
    if len(edge_ids) != len(set(edge_ids)):
        errors.append("连线 ID 重复")
    nodes = {node.id: node for node in graph.nodes}
    if not nodes:
        errors.append("画布为空，请先拖入节点")
        return errors

    for edge in graph.edges:
        if edge.source not in nodes:
            errors.append(f"连线 {edge.id} 的起点不存在")
        if edge.target not in nodes:
            errors.append(f"连线 {edge.id} 的终点不存在")
        if edge.source == edge.target:
            errors.append(f"连线 {edge.id} 不能指向自己")
    errors.extend(_detect_cycle(graph))

    starts = [node for node in graph.nodes if node.type == "start"]
    ends = [node for node in graph.nodes if node.type == "end"]
    handlers = [node for node in graph.nodes if node.type == "handler"]
    if len(starts) > 1:
        errors.append("只能有一个开始节点")
    for node in graph.nodes:
        incoming = [edge for edge in graph.edges if edge.target == node.id]
        outgoing = _outgoing(graph.edges, node.id)
        if node.type == "start" and incoming:
            errors.append(f"开始节点「{node.data.label}」不能有入线")
        if node.type == "end" and outgoing:
            errors.append(f"结束节点「{node.data.label}」不能有出线")
        if node.type == "handler" and not (node.data.handler or "").strip():
            if strict:
                errors.append(f"任务节点「{node.data.label}」未选择处理器")
        if node.type == "condition":
            if strict and not node.data.condition:
                errors.append(f"条件节点「{node.data.label}」未配置判断规则")
            branches = {edge.sourceHandle for edge in outgoing}
            if strict and not branches.intersection({"true", "false"}):
                errors.append(f"条件节点「{node.data.label}」至少需要一条「是/否」出线")

    specs = _spec_map()
    for node in handlers:
        key = (node.data.handler or "").strip()
        if not key:
            continue
        spec = specs.get(key)
        if not spec:
            errors.append(f"节点「{node.data.label}」引用了不存在的处理器：{key}")
            continue
        params = _normalize_params(node, spec)
        for definition in spec.get("params", []) or []:
            name = definition["name"]
            if definition.get("required") and params.get(name) in (None, ""):
                errors.append(f"节点「{node.data.label}」缺少必填参数：{definition['label']}")
            value = params.get(name)
            if value is None or value == "":
                continue
            kind = definition.get("type", "string")
            if kind == "int":
                try:
                    int(value)
                except (TypeError, ValueError):
                    errors.append(f"节点「{node.data.label}」参数「{definition['label']}」必须是整数")
            elif kind == "float":
                try:
                    float(value)
                except (TypeError, ValueError):
                    errors.append(f"节点「{node.data.label}」参数「{definition['label']}」必须是数字")

    if strict:
        if len(starts) != 1:
            errors.append("运行前必须且只能有一个开始节点")
        if not ends:
            errors.append("至少需要一个结束节点")
        if not handlers:
            errors.append("至少需要一个任务节点")
        if starts and not errors:
            reached = _reachable(graph, starts[0].id)
            for node in graph.nodes:
                if node.id not in reached:
                    errors.append(f"节点「{node.data.label}」无法从开始节点到达")
            for node in graph.nodes:
                if node.type in {"start", "handler", "condition"} and not _outgoing(graph.edges, node.id):
                    errors.append(f"节点「{node.data.label}」没有后继节点")

    return errors


def _jsonable(value: Any) -> Any:
    try:
        return jsonable_encoder(value)
    except Exception:  # noqa: BLE001
        return str(value)


async def run_graph(graph: GraphSchema) -> dict[str, Any]:
    errors = validate_graph(graph, strict=True)
    if errors:
        raise GraphValidationError(errors)

    nodes = {node.id: node for node in graph.nodes}
    start = next(node for node in graph.nodes if node.type == "start")
    specs = _spec_map()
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
    started_at = datetime.now(UTC)
    run_started = time.perf_counter()

    def log_line(message: str) -> None:
        logs.append(f"{datetime.now(UTC).strftime('%H:%M:%S')}  {message}")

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
        node_started = time.perf_counter()
        try:
            if node.type == "condition":
                condition = node.data.condition
                actual = _path_value(last_output, condition.field) if condition else None
                matched = bool(
                    condition and _condition_matches(actual, condition.value, condition.operator)
                )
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
                spec = specs.get(key)
                handler = SchedulerUtil.resolve_builtin_handler(f"builtin:{key}")
                if handler is None or spec is None:
                    raise ValueError(f"处理器不可用：{key}")
                params = _normalize_params(node, spec)
                if inspect.iscoroutinefunction(handler):
                    output = await asyncio.wait_for(handler(**params), timeout=MAX_NODE_SECONDS)
                else:
                    output = await asyncio.wait_for(
                        asyncio.to_thread(handler, **params),
                        timeout=MAX_NODE_SECONDS,
                    )
                output = _jsonable(output)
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
            result["duration_ms"] = round((time.perf_counter() - node_started) * 1000)

    error: str | None = None
    try:
        await visit(start.id, None)
        status = "success"
    except Exception as exc:  # noqa: BLE001
        status = "failed"
        error = str(exc)
        logger.warning(f"任务编排运行失败: {error}")

    for node_id, result in results.items():
        if result["status"] == "pending":
            result["status"] = "skipped"
            if node_id not in visited:
                log_line(f"跳过「{result['label']}」")

    ended_at = datetime.now(UTC)
    return {
        "status": status,
        "error": error,
        "nodes": list(results.values()),
        "logs": logs,
        "started_at": started_at,
        "ended_at": ended_at,
        "duration_ms": round((time.perf_counter() - run_started) * 1000),
    }
