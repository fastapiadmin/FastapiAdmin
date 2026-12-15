"""任务编排纯图校验。

不依赖调度器；DBOS workflow 和保存草稿共用同一套结构与参数校验。
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from fastapi.encoders import jsonable_encoder

from app.core.handler_registry import list_handlers

from .schema import GraphNodeSchema, GraphSchema

MAX_NODE_SECONDS = 65


class GraphValidationError(ValueError):
    """图校验失败，携带人类可读的逐条错误。"""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("；".join(errors))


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
        if node.type == "approval":
            params = node.data.params or {}
            try:
                timeout_seconds = int(params.get("timeout_seconds", 3600))
            except (TypeError, ValueError):
                errors.append(f"审批节点「{node.data.label}」的 timeout_seconds 必须是整数")
            else:
                if timeout_seconds < 1 or timeout_seconds > 86400:
                    errors.append(f"审批节点「{node.data.label}」的 timeout_seconds 必须在 1–86400 之间")
        if node.type == "handler" and not (node.data.handler or "").strip():
            if strict:
                errors.append(f"任务节点「{node.data.label}」未选择处理器")
        if node.type == "condition":
            if strict and not node.data.condition:
                errors.append(f"条件节点「{node.data.label}」未配置判断规则")
            branches = {edge.sourceHandle for edge in outgoing}
            if strict and not branches.intersection({"true", "false"}):
                errors.append(f"条件节点「{node.data.label}」至少需要一条「是/否」出线")

    specs = {item["key"]: item for item in list_handlers(include_async=True, include_scheduled=True)["items"]}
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
        if not handlers and not any(node.type == "approval" for node in graph.nodes):
            errors.append("至少需要一个任务节点或人工审批节点")
        if starts and not errors:
            reached = _reachable(graph, starts[0].id)
            for node in graph.nodes:
                if node.id not in reached:
                    errors.append(f"节点「{node.data.label}」无法从开始节点到达")
            for node in graph.nodes:
                if node.type in {"start", "handler", "condition", "approval"} and not _outgoing(graph.edges, node.id):
                    errors.append(f"节点「{node.data.label}」没有后继节点")

    return errors


def _jsonable(value: Any) -> Any:
    try:
        return jsonable_encoder(value)
    except Exception:  # noqa: BLE001
        return str(value)


