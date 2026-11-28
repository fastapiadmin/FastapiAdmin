"""Workflow condition/expression unit tests (no database)."""

from app.modules.task.workflow.service import _condition_matches, _value


def test_value_supports_dotted_paths() -> None:
    assert _value({"user": {"amount": 120}}, "user.amount") == 120
    assert _value({"user": {}}, "user.amount") is None
    assert _value({}, "") is None


def test_condition_operators() -> None:
    ctx = {"amount": 120, "name": "Alice", "tags": ["a", "b"]}
    assert _condition_matches(ctx, {"field": "amount", "operator": "gt", "value": 100})
    assert _condition_matches(ctx, {"field": "amount", "operator": "gte", "value": 120})
    assert _condition_matches(ctx, {"field": "amount", "operator": "lt", "value": 121})
    assert _condition_matches(ctx, {"field": "name", "operator": "contains", "value": "lic"})
    assert not _condition_matches(ctx, {"field": "amount", "operator": "lt", "value": 120})
    assert not _condition_matches(ctx, {"field": "amount", "operator": "unknown", "value": 120})
    assert not _condition_matches(ctx, {"field": "", "operator": "eq", "value": None})


def test_condition_values_from_text_input() -> None:
    """画布/表单的条件值来自文本输入，数字/布尔比较不能被静默判为不满足。"""
    ctx = {"amount": 1000, "active": True, "name": "Alice"}
    assert _condition_matches(ctx, {"field": "amount", "operator": "gte", "value": "1000"})
    assert _condition_matches(ctx, {"field": "amount", "operator": "eq", "value": "1000"})
    assert _condition_matches(ctx, {"field": "amount", "operator": "gt", "value": "999.5"})
    assert _condition_matches(ctx, {"field": "active", "operator": "eq", "value": "true"})
    assert not _condition_matches(ctx, {"field": "amount", "operator": "gt", "value": "2000"})
    assert _condition_matches(ctx, {"field": "name", "operator": "eq", "value": "Alice"})
