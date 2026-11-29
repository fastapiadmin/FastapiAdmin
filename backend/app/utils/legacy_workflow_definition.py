"""流程定义契约（schema v2）。

这一层只处理"定义/字段/条件/图"的纯逻辑，不碰数据库与会话：
- Pydantic 模型：``WorkflowDefinition`` / ``FlowNode`` / ``Edge`` / ``FieldDef`` ...
- ``validate_definition``：V1–V28，保存与发布共用同一实现。
- ``validate_and_clean_data``：发起时的字段级校验与清洗。
- ``eval_condition``：结构化条件组求值（三值语义，异常不吞）。
- ``convert_linear_steps``：旧 ``steps`` → v2 定义，供 Alembic 回填使用。

P0 的执行模型仍是线性/单令牌；``gate`` 仅用于兼容旧版"条件节点"的精确语义，
新流程不会从设计器创建它（``legacy=True``）。
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = 2

FIELD_TYPES = ("text", "textarea", "number", "decimal", "boolean", "date", "select", "file")
NODE_TYPES = ("start", "approval", "end", "gate")
EDGE_ON = ("always", "approve", "reject", "pass", "fail")
OUTCOMES = ("approved", "rejected")

NODE_ID_RE = re.compile(r"^n_[a-z0-9][a-z0-9_]{1,30}$")
EDGE_ID_RE = re.compile(r"^e[a-z0-9][a-z0-9_]{0,31}$")
FIELD_KEY_RE = re.compile(r"^[a-z][a-z0-9_]{1,31}$")

CMP_BY_TYPE: dict[str, set[str]] = {
    "text": {"eq", "ne", "contains", "in"},
    "textarea": {"eq", "ne", "contains", "in"},
    "number": {"eq", "ne", "gt", "gte", "lt", "lte", "in"},
    "decimal": {"eq", "ne", "gt", "gte", "lt", "lte", "in"},
    "boolean": {"eq"},
    "date": {"eq", "ne", "gt", "gte", "lt", "lte", "in"},
    "select": {"eq", "ne", "in"},
    "file": set(),
}

NUMERIC_TYPES = {"number", "decimal"}
TEXT_TYPES = {"text", "textarea", "select"}


class DefinitionIssue(BaseModel):
    code: str
    level: Literal["error", "warning"] = "error"
    node_id: str | None = None
    field_key: str | None = None
    message: str
    fix_hint: str | None = None


class FieldOption(BaseModel):
    value: str
    label: str


class FieldDef(BaseModel):
    key: str
    label: str
    type: Literal["text", "textarea", "number", "decimal", "boolean", "date", "select", "file"]
    required: bool = False
    default: Any = None
    help: str | None = None
    placeholder: str | None = None
    options: list[FieldOption] | None = None
    min_value: str | None = None
    max_value: str | None = None
    max_length: int | None = None
    scale: int | None = None
    multiple: bool | None = None
    max_count: int | None = None
    max_size_mb: int | None = None
    width: Literal["half", "full"] | None = None
    approval_visible: bool | None = None


class ConditionLeaf(BaseModel):
    field: str
    cmp: str
    value: Any = None


class ConditionGroup(BaseModel):
    op: Literal["and", "or"] = "and"
    items: list[ConditionLeaf | ConditionGroup] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


ConditionGroup.model_rebuild()


class AssigneeSpec(BaseModel):
    kind: Literal["user", "dept_leader", "initiator"]
    user_id: int | None = None
    level: int | None = None
    of: Literal["initiator"] | None = None


class NodePolicy(BaseModel):
    allow_transfer: bool = True
    allow_add_sign: bool = False


class FlowNode(BaseModel):
    id: str
    type: Literal["start", "approval", "end", "gate"]
    name: str
    assignee: AssigneeSpec | None = None
    when: ConditionGroup | None = None
    policy: NodePolicy | None = None
    due_hours: int | None = None
    description: str | None = None
    outcome: Literal["approved", "rejected"] | None = None
    legacy: bool = False


class FlowEdge(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    id: str
    from_: str = Field(alias="from")
    to: str
    on: Literal["always", "approve", "reject", "pass", "fail"] = "always"


class WithdrawSettings(BaseModel):
    enabled: bool = True
    window_minutes: int = 0


class NotifySettings(BaseModel):
    on_task_created: bool = True
    on_overdue: bool = True


class WorkflowSettings(BaseModel):
    skip_policy: Literal["auto_approve", "reject"] | None = None
    withdraw: WithdrawSettings = Field(default_factory=WithdrawSettings)
    sla_hours: int | None = None
    notify: NotifySettings = Field(default_factory=NotifySettings)


class WorkflowDefinition(BaseModel):
    schema_version: int = SCHEMA_VERSION
    key: str
    name: str
    fields: list[FieldDef] = Field(default_factory=list)
    nodes: list[FlowNode] = Field(default_factory=list)
    edges: list[FlowEdge] = Field(default_factory=list)
    settings: WorkflowSettings = Field(default_factory=WorkflowSettings)

    def node(self, node_id: str | None) -> FlowNode | None:
        return next((node for node in self.nodes if node.id == node_id), None)

    def out_edges(self, node_id: str) -> list[FlowEdge]:
        return [edge for edge in self.edges if edge.from_ == node_id]

    def edge(self, node_id: str, on: str) -> FlowEdge | None:
        return next((edge for edge in self.edges if edge.from_ == node_id and edge.on == on), None)

    def field_map(self) -> dict[str, FieldDef]:
        return {field.key: field for field in self.fields}


class FieldValidationError(Exception):
    def __init__(self, issues: list[DefinitionIssue]) -> None:
        self.issues = issues
        super().__init__("字段校验失败")


class ConditionEvalError(Exception):
    pass


def _canonical(definition: WorkflowDefinition) -> str:
    payload = definition.model_dump(mode="json", exclude_none=True, by_alias=True)
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def definition_checksum(definition: WorkflowDefinition) -> str:
    return hashlib.sha256(_canonical(definition).encode("utf-8")).hexdigest()


def _parse_bool(value: Any) -> bool | None:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in {"true", "1", "yes", "是"}:
            return True
        if lowered in {"false", "0", "no", "否"}:
            return False
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    return None


def _parse_decimal(value: Any, scale: int = 2) -> str | None:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    if not number.is_finite():
        return None
    quant = Decimal(1).scaleb(-scale)
    return str(number.quantize(quant))


def _parse_date(value: Any) -> date | None:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    return None


def _compare(left: Any, cmp: str, right: Any, field_type: str) -> bool:
    if left is None:
        return False
    if cmp == "contains":
        return str(right) in str(left)
    if cmp == "in":
        if not isinstance(right, list):
            raise ConditionEvalError("in 条件的值必须是数组")
        return left in right
    if field_type in NUMERIC_TYPES:
        try:
            left_v = Decimal(str(left))
            right_v = Decimal(str(right))
        except (InvalidOperation, ValueError, TypeError) as exc:
            raise ConditionEvalError(f"数值条件无法解析: {left!r} / {right!r}") from exc
        left, right = left_v, right_v
    elif field_type == "date":
        left_v = _parse_date(left)
        right_v = _parse_date(right)
        if left_v is None or right_v is None:
            raise ConditionEvalError(f"日期条件无法解析: {left!r} / {right!r}")
        left, right = left_v, right_v
    elif field_type == "boolean":
        left_v = _parse_bool(left)
        right_v = _parse_bool(right)
        if left_v is None or right_v is None:
            raise ConditionEvalError(f"布尔条件无法解析: {left!r} / {right!r}")
        left, right = left_v, right_v
    elif field_type in TEXT_TYPES:
        left, right = str(left), str(right)

    try:
        if cmp == "eq":
            return left == right
        if cmp == "ne":
            return left != right
        if cmp == "gt":
            return left > right
        if cmp == "gte":
            return left >= right
        if cmp == "lt":
            return left < right
        if cmp == "lte":
            return left <= right
    except TypeError as exc:
        raise ConditionEvalError(f"条件比较类型不匹配: {left!r} {cmp} {right!r}") from exc
    raise ConditionEvalError(f"不支持的条件运算符: {cmp}")


def _eval_group(group: ConditionGroup, data: dict[str, Any], fields: dict[str, FieldDef]) -> bool:
    results: list[bool] = []
    for item in group.items:
        if isinstance(item, ConditionGroup):
            results.append(_eval_group(item, data, fields))
            continue
        field = fields.get(item.field)
        if field is None:
            raise ConditionEvalError(f"条件引用了不存在的字段: {item.field}")
        if item.cmp not in CMP_BY_TYPE.get(field.type, set()):
            raise ConditionEvalError(f"字段 {field.key} 不支持运算符 {item.cmp}")
        results.append(_compare(data.get(item.field), item.cmp, item.value, field.type))
    return all(results) if group.op == "and" else any(results)


def eval_condition(when: ConditionGroup | None, data: dict[str, Any], definition: WorkflowDefinition) -> bool:
    if when is None:
        return True
    return _eval_group(when, data, definition.field_map())


def _field_issue(field: FieldDef, code: str, message: str) -> DefinitionIssue:
    return DefinitionIssue(
        code=code,
        field_key=field.key,
        message=f"字段「{field.label}」{message}",
        fix_hint="修正字段定义或提交值",
    )


def _validate_value(field: FieldDef, value: Any) -> Any:
    """按字段类型校验并规范化一个提交值；返回规范化后的值。"""
    if value is None or value == "":
        return None
    if field.type in {"text", "textarea"}:
        if not isinstance(value, str):
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是文本")])
        max_length = field.max_length or (5000 if field.type == "textarea" else 200)
        if len(value) > max_length:
            raise FieldValidationError([_field_issue(field, "FIELD_LENGTH", f"长度不能超过 {max_length}")])
        return value
    if field.type == "number":
        if isinstance(value, bool):
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是整数")])
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是整数")]) from exc
        if field.min_value is not None and Decimal(str(number)) < Decimal(field.min_value):
            raise FieldValidationError([_field_issue(field, "FIELD_RANGE", f"不能小于 {field.min_value}")])
        if field.max_value is not None and Decimal(str(number)) > Decimal(field.max_value):
            raise FieldValidationError([_field_issue(field, "FIELD_RANGE", f"不能大于 {field.max_value}")])
        return number
    if field.type == "decimal":
        if isinstance(value, bool):
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是数字")])
        normalized = _parse_decimal(value, field.scale or 2)
        if normalized is None:
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是数字")])
        numeric = Decimal(normalized)
        if field.min_value is not None and numeric < Decimal(field.min_value):
            raise FieldValidationError([_field_issue(field, "FIELD_RANGE", f"不能小于 {field.min_value}")])
        if field.max_value is not None and numeric > Decimal(field.max_value):
            raise FieldValidationError([_field_issue(field, "FIELD_RANGE", f"不能大于 {field.max_value}")])
        return normalized
    if field.type == "boolean":
        parsed = _parse_bool(value)
        if parsed is None:
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是布尔值")])
        return parsed
    if field.type == "date":
        parsed = _parse_date(value)
        if parsed is None:
            raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "必须是 YYYY-MM-DD")])
        return parsed.isoformat()
    if field.type == "select":
        options = {option.value for option in (field.options or [])}
        if not isinstance(value, str) or value not in options:
            raise FieldValidationError([_field_issue(field, "FIELD_OPTION", "不在选项范围内")])
        return value
    if field.type == "file":
        if not isinstance(value, list) or any(not isinstance(item, int) for item in value):
            raise FieldValidationError([_field_issue(field, "FIELD_FILE", "必须是附件 ID 数组")])
        max_count = field.max_count or 1
        if len(value) > max_count:
            raise FieldValidationError([_field_issue(field, "FIELD_FILE", f"最多 {max_count} 个附件")])
        return value
    raise FieldValidationError([_field_issue(field, "FIELD_TYPE", "类型不支持")])


def validate_and_clean_data(
    definition: WorkflowDefinition, data: dict[str, Any] | None
) -> tuple[dict[str, Any], list[str]]:
    """按字段契约校验并清洗提交数据；未知键丢弃并返回。"""
    raw = data if isinstance(data, dict) else {}
    cleaned: dict[str, Any] = {}
    errors: list[DefinitionIssue] = []
    for field in definition.fields:
        value = raw.get(field.key, field.default)
        try:
            normalized = _validate_value(field, value)
        except FieldValidationError as exc:
            errors.extend(exc.issues)
            continue
        if normalized is None and field.required:
            errors.append(_field_issue(field, "FIELD_REQUIRED", "为必填项"))
            continue
        if normalized is not None:
            cleaned[field.key] = normalized
    unknown = [key for key in raw if key not in {field.key for field in definition.fields}]
    if errors:
        raise FieldValidationError(errors)
    return cleaned, unknown


def _reachable_outcomes(
    definition: WorkflowDefinition, start_id: str, labels: set[str]
) -> set[str]:
    """沿指定标签的边遍历，返回可达 end 的 outcome 集合。"""
    seen: set[str] = set()
    stack = [start_id]
    outcomes: set[str] = set()
    while stack:
        node_id = stack.pop()
        if node_id in seen:
            continue
        seen.add(node_id)
        for edge in definition.edges:
            if edge.from_ != node_id or edge.on not in labels:
                continue
            node = definition.node(edge.to)
            if node is None:
                continue
            if node.type == "end" and node.outcome:
                outcomes.add(node.outcome)
            else:
                stack.append(node.id)
    return outcomes


def validate_definition(
    definition: WorkflowDefinition,
    *,
    known_user_ids: set[int] | None = None,
    known_dept_leader_ids: set[int] | None = None,
) -> list[DefinitionIssue]:
    issues: list[DefinitionIssue] = []

    def error(code: str, message: str, *, node_id: str | None = None, field_key: str | None = None, hint: str | None = None) -> None:
        issues.append(DefinitionIssue(code=code, message=message, node_id=node_id, field_key=field_key, fix_hint=hint))

    def warning(code: str, message: str, *, node_id: str | None = None, field_key: str | None = None, hint: str | None = None) -> None:
        issues.append(DefinitionIssue(code=code, level="warning", message=message, node_id=node_id, field_key=field_key, fix_hint=hint))

    if definition.schema_version != SCHEMA_VERSION:
        error("DEF_SCHEMA_VERSION", "定义版本必须是 2")
    if len(definition.fields) > 40:
        error("DEF_LIMIT", "字段不能超过 40 个")
    if len(definition.nodes) > 50:
        error("DEF_LIMIT", "节点不能超过 50 个")
    if len(definition.edges) > 120:
        error("DEF_LIMIT", "边不能超过 120 条")
    if len(definition.name) > 64:
        error("DEF_LIMIT", "流程名称不能超过 64 字")

    field_keys: set[str] = set()
    for field in definition.fields:
        if not FIELD_KEY_RE.match(field.key) or field.key.startswith(("sys_", "_")):
            error("DEF_FIELD_KEY", f"字段 key 非法：{field.key}", field_key=field.key)
        if field.key in field_keys:
            error("DEF_FIELD_KEY", f"字段 key 重复：{field.key}", field_key=field.key)
        field_keys.add(field.key)
        if not field.label or len(field.label) > 32:
            error("DEF_FIELD_TYPE", f"字段 {field.key} 的 label 必须为 1–32 字", field_key=field.key)
        if field.type not in FIELD_TYPES:
            error("DEF_FIELD_TYPE", f"字段 {field.key} 类型非法", field_key=field.key)
        if field.type == "select":
            options = field.options or []
            if not (2 <= len(options) <= 50) or len({item.value for item in options}) != len(options):
                error("DEF_FIELD_TYPE", f"字段 {field.key} 的选项必须为 2–50 个且 value 唯一", field_key=field.key)
        if field.type == "decimal" and field.scale is not None and not (0 <= field.scale <= 4):
            error("DEF_FIELD_TYPE", f"字段 {field.key} 的 scale 必须在 0–4", field_key=field.key)
        if field.default is not None:
            try:
                _validate_value(field, field.default)
            except FieldValidationError:
                error("DEF_FIELD_DEFAULT", f"字段 {field.key} 的默认值不合法", field_key=field.key)

    fields = definition.field_map()
    node_ids: set[str] = set()
    start_nodes = [node for node in definition.nodes if node.type == "start"]
    approval_nodes = [node for node in definition.nodes if node.type == "approval"]
    ends = [node for node in definition.nodes if node.type == "end"]

    if len(start_nodes) != 1:
        error("DEF_START", "必须恰好有 1 个开始节点")
    if not approval_nodes:
        error("DEF_NO_APPROVAL", "至少需要 1 个审批节点")
    if not any(node.outcome == "approved" for node in ends):
        error("DEF_END", "缺少 outcome=approved 的结束节点")
    if not any(node.outcome == "rejected" for node in ends):
        error("DEF_END", "缺少 outcome=rejected 的结束节点")

    for node in definition.nodes:
        if not NODE_ID_RE.match(node.id):
            error("DEF_NODE_ID", f"节点 ID 非法：{node.id}", node_id=node.id)
        if node.id in node_ids:
            error("DEF_NODE_ID", f"节点 ID 重复：{node.id}", node_id=node.id)
        node_ids.add(node.id)
        if not node.name or len(node.name) > 32:
            error("DEF_LIMIT", f"节点 {node.id} 的名称必须为 1–32 字", node_id=node.id)
        if node.type == "end" and node.outcome not in OUTCOMES:
            error("DEF_END", f"结束节点 {node.id} 必须声明 outcome", node_id=node.id)
        if node.type == "gate" and not node.legacy:
            error("DEF_GATE_LEGACY", "gate 节点仅用于旧流程兼容，新流程请使用节点适用条件", node_id=node.id)
        if node.type == "gate" and node.when is None:
            error("DEF_COND_SHAPE", "gate 节点必须配置条件", node_id=node.id)
        if node.type == "approval":
            if node.assignee is None:
                error("DEF_ASSIGNEE", f"审批节点 {node.name} 未设置审批人", node_id=node.id)
            elif node.assignee.kind == "user":
                if not node.assignee.user_id:
                    error("DEF_ASSIGNEE", f"审批节点 {node.name} 未选择用户", node_id=node.id)
                elif known_user_ids is not None and node.assignee.user_id not in known_user_ids:
                    error("DEF_ASSIGNEE", f"审批节点 {node.name} 的审批人不存在或已停用", node_id=node.id)
            elif node.assignee.kind == "dept_leader":
                if node.assignee.level not in (1, 2, 3):
                    error("DEF_ASSIGNEE", f"审批节点 {node.name} 的部门层级必须是 1–3", node_id=node.id)
                if known_dept_leader_ids is not None and not known_dept_leader_ids:
                    error("DEF_ASSIGNEE", "当前组织架构未配置部门负责人，无法使用「部门负责人」审批人", node_id=node.id)

    # 边与图
    edge_ids: set[str] = set()
    for edge in definition.edges:
        if not EDGE_ID_RE.match(edge.id):
            error("DEF_EDGE_REF", f"边 ID 非法：{edge.id}")
        if edge.id in edge_ids:
            error("DEF_EDGE_REF", f"边 ID 重复：{edge.id}")
        edge_ids.add(edge.id)
        if edge.from_ not in node_ids or edge.to not in node_ids:
            error("DEF_EDGE_REF", f"边 {edge.id} 引用了不存在的节点", node_id=edge.from_)

    for node in definition.nodes:
        out_edges = definition.out_edges(node.id)
        if node.type == "start":
            if len(out_edges) != 1 or out_edges[0].on != "always":
                error("DEF_START_EDGE", "开始节点必须恰好有 1 条 on=always 的出边", node_id=node.id)
        elif node.type == "end":
            if out_edges:
                error("DEF_END_EDGE", "结束节点不能有出边", node_id=node.id)
        elif node.type == "approval":
            approve = [edge for edge in out_edges if edge.on == "approve"]
            reject = [edge for edge in out_edges if edge.on == "reject"]
            if len(out_edges) != 2 or len(approve) != 1 or len(reject) != 1:
                error("DEF_APPROVAL_EDGES", "审批节点必须恰好有 1 条 approve 和 1 条 reject 出边", node_id=node.id)
        elif node.type == "gate":
            passed = [edge for edge in out_edges if edge.on == "pass"]
            failed = [edge for edge in out_edges if edge.on == "fail"]
            if len(out_edges) != 2 or len(passed) != 1 or len(failed) != 1:
                error("DEF_APPROVAL_EDGES", "gate 节点必须恰好有 1 条 pass 和 1 条 fail 出边", node_id=node.id)
                error("DEF_GATE_EDGES", "gate 节点出边不合法", node_id=node.id)

    # 环与可达性
    visiting: set[str] = set()
    visited: set[str] = set()

    def dfs(node_id: str) -> bool:
        if node_id in visiting:
            return False
        if node_id in visited:
            return True
        visiting.add(node_id)
        for edge in definition.out_edges(node_id):
            if not dfs(edge.to):
                return False
        visiting.remove(node_id)
        visited.add(node_id)
        return True

    if start_nodes:
        if not dfs(start_nodes[0].id):
            error("DEF_CYCLE", "流程存在环")
        unreachable = [node.id for node in definition.nodes if node.id not in visited]
        if unreachable:
            error("DEF_UNREACHABLE", f"节点不可达：{', '.join(unreachable[:5])}")

    # 出口语义（P0 单路径 + legacy gate）
    for node in approval_nodes:
        approve_path = _reachable_outcomes(definition, node.id, {"approve", "pass", "always"})
        reject_path = _reachable_outcomes(definition, node.id, {"reject", "fail"})
        if approve_path != {"approved"}:
            error("DEF_OUTCOME", f"审批节点 {node.name} 的通过路径未到达 approved 结束节点", node_id=node.id)
        if "rejected" not in reject_path:
            error("DEF_OUTCOME", f"审批节点 {node.name} 的拒绝路径未到达 rejected 结束节点", node_id=node.id)

    # 条件与 skip policy
    guard_nodes = [node for node in approval_nodes if node.when is not None] + [
        node for node in definition.nodes if node.type == "gate"
    ]
    if any(node.when is not None for node in approval_nodes) and definition.settings.skip_policy is None:
        error("DEF_SKIP_POLICY", "有节点配置了适用条件，必须显式设置 skip_policy")
    if approval_nodes and all(node.when is not None for node in approval_nodes):
        warning("DEF_ALL_SKIP", "所有审批节点都配置了条件，可能全部被跳过")

    def check_group(group: ConditionGroup, depth: int, node_id: str) -> None:
        if depth > 2:
            error("DEF_COND_SHAPE", "条件嵌套不能超过 2 层", node_id=node_id)
        if not (1 <= len(group.items) <= 10):
            error("DEF_COND_SHAPE", "每组条件必须有 1–10 项", node_id=node_id)
        for item in group.items:
            if isinstance(item, ConditionGroup):
                check_group(item, depth + 1, node_id)
                continue
            field = fields.get(item.field)
            if field is None:
                error("DEF_COND_FIELD", f"条件引用了未声明字段：{item.field}", node_id=node_id, field_key=item.field)
                continue
            if item.cmp not in CMP_BY_TYPE.get(field.type, set()):
                error("DEF_COND_TYPE", f"字段「{field.label}」不支持运算符 {item.cmp}", node_id=node_id, field_key=field.key)
            if field.type == "file":
                error("DEF_COND_TYPE", "附件字段不能用于条件", node_id=node_id, field_key=field.key)

    for node in guard_nodes:
        if node.when is not None:
            check_group(node.when, 1, node.id)

    # 数值约束
    for node in definition.nodes:
        if node.type == "approval" and node.due_hours is not None and not (1 <= node.due_hours <= 720):
            error("DEF_DUE", f"节点 {node.name} 的 due_hours 必须在 1–720", node_id=node.id)
    sla = definition.settings.sla_hours
    if sla is not None and not (1 <= sla <= 8760):
        error("DEF_DUE", "sla_hours 必须在 1–8760")
    window = definition.settings.withdraw.window_minutes
    if not (0 <= window <= 10080):
        error("DEF_DUE", "withdraw.window_minutes 必须在 0–10080")
    if definition.settings.withdraw.enabled is False and window:
        warning("DEF_DUE", "已禁用撤回，撤回窗口不会生效")

    # 部门负责人 + 指定用户范围的提示
    if any(node.assignee and node.assignee.kind == "dept_leader" for node in approval_nodes):
        warning("DEF_DEPT_LEADER_SCOPE", "使用部门负责人审批时，请确认组织架构已维护负责人")

    return issues


def convert_linear_steps(
    steps: list[dict[str, Any]] | None,
    *,
    workflow_key: str,
    workflow_name: str,
) -> WorkflowDefinition:
    """旧版线性 steps → v2 定义。

    旧引擎的 condition 是"就地判断、失败即拒绝"，为了不改变历史语义，
    这里把它转成 legacy gate（pass/fail 两条固定出边），而不是合并到后续审批节点的 when。
    新流程不使用 gate；P1 的 XOR 分支会取代它。
    """
    steps = steps or []
    fields: list[FieldDef] = []
    field_by_key: dict[str, FieldDef] = {}
    field_by_raw: dict[str, FieldDef] = {}
    nodes: list[FlowNode] = [FlowNode(id="n_start", type="start", name="开始")]
    edges: list[FlowEdge] = []
    sequence: list[FlowNode] = []

    def field_key(raw: str) -> str:
        key = re.sub(r"[^a-z0-9_]", "_", str(raw or "field").lower())
        key = re.sub(r"_+", "_", key).strip("_") or "field"
        if not key[0].isalpha():
            key = f"f_{key}"
        key = key[:32]
        while key in field_by_key:
            key = f"{key[:30]}_{len(field_by_key)}"
        return key

    def infer_field(step: dict[str, Any]) -> FieldDef:
        raw_key = str(step.get("field") or "field")
        if raw_key in field_by_raw:
            return field_by_raw[raw_key]
        value = step.get("value")
        operator = str(step.get("operator") or "eq")
        if isinstance(value, bool):
            type_ = "boolean"
        elif isinstance(value, int):
            type_ = "number"
        elif isinstance(value, float):
            type_ = "decimal"
        elif isinstance(value, str) and operator in {"gt", "gte", "lt", "lte"} and value.strip().replace(".", "", 1).lstrip("-").isdigit():
            type_ = "decimal"
        else:
            type_ = "text"
        key = field_key(raw_key)
        field = FieldDef(key=key, label=raw_key[:32] or key, type=type_, required=True)
        field_by_key[key] = field
        field_by_raw[raw_key] = field
        fields.append(field)
        return field

    def normalize(value: Any, field: FieldDef) -> Any:
        if field.type == "number":
            try:
                return int(value)
            except (TypeError, ValueError):
                return value
        if field.type == "decimal":
            return _parse_decimal(value, 2) or str(value)
        if field.type == "boolean":
            return _parse_bool(value) if _parse_bool(value) is not None else value
        return value

    for index, step in enumerate(steps, start=1):
        step_type = str(step.get("type") or "approval")
        name = str(step.get("name") or ("审批" if step_type == "approval" else "条件校验"))[:32]
        if step_type == "condition":
            field = infer_field(step)
            cmp = str(step.get("operator") or "eq")
            leaf = ConditionLeaf(field=field.key, cmp=cmp, value=normalize(step.get("value"), field))
            sequence.append(
                FlowNode(
                    id=f"n_g{index}",
                    type="gate",
                    name=name,
                    when=ConditionGroup(op="and", items=[leaf]),
                    legacy=True,
                )
            )
        else:
            assignee_id = step.get("assignee_id")
            assignee = (
                AssigneeSpec(kind="user", user_id=int(assignee_id))
                if assignee_id
                else AssigneeSpec(kind="initiator")
            )
            sequence.append(
                FlowNode(
                    id=f"n_a{index}",
                    type="approval",
                    name=name,
                    assignee=assignee,
                    policy=NodePolicy(),
                )
            )

    nodes.extend(sequence)
    end_ok = FlowNode(id="n_end_ok", type="end", name="审批通过", outcome="approved")
    end_no = FlowNode(id="n_end_no", type="end", name="审批拒绝", outcome="rejected")
    nodes.extend([end_ok, end_no])

    edge_index = 1

    def add_edge(from_id: str, to_id: str, on: str) -> None:
        nonlocal edge_index
        edges.append(FlowEdge(id=f"e{edge_index}", **{"from": from_id}, to=to_id, on=on))
        edge_index += 1

    if not sequence:
        sequence = [FlowNode(id="n_a1", type="approval", name="审批", assignee=AssigneeSpec(kind="initiator"))]
        nodes.insert(-2, sequence[0])

    add_edge("n_start", sequence[0].id, "always")
    for current, nxt in zip(sequence[:-1], sequence[1:], strict=True):
        add_edge(current.id, nxt.id, "approve" if current.type == "approval" else "pass")
        if current.type == "approval":
            add_edge(current.id, end_no.id, "reject")
        else:
            add_edge(current.id, end_no.id, "fail")
    last = sequence[-1]
    add_edge(last.id, end_ok.id, "approve" if last.type == "approval" else "pass")
    if last.type == "approval":
        add_edge(last.id, end_no.id, "reject")
    else:
        add_edge(last.id, end_no.id, "fail")

    return WorkflowDefinition(
        key=workflow_key,
        name=workflow_name,
        fields=fields,
        nodes=nodes,
        edges=edges,
        settings=WorkflowSettings(
            skip_policy=None,
            withdraw=WithdrawSettings(enabled=True, window_minutes=0),
        ),
    )
