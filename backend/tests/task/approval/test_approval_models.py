"""审批中心三张业务表的结构契约测试。"""

from sqlalchemy import JSON

from app.modules.task.approval.model import (
    ApprovalEventModel,
    ApprovalRequestModel,
    ApprovalStepModel,
)


def _json_column_names(table) -> set[str]:
    return {
        column.name
        for column in table.columns
        if isinstance(column.type, JSON) or column.type.__class__.__name__ == "JSONB"
    }


def test_approval_request_table_contract() -> None:
    table = ApprovalRequestModel.__table__

    assert table.name == "task_approval_request"
    assert {
        "template_code",
        "title",
        "applicant_id",
        "applicant_name",
        "dept_id",
        "payload",
        "summary",
        "status",
        "current_step",
        "total_steps",
        "result",
        "finished_time",
    } <= set(table.c.keys())
    assert table.c.status.default.arg == "pending"
    assert table.c.current_step.default.arg == 1
    assert table.c.total_steps.default.arg == 1
    assert table.c.dept_id.nullable is True
    assert table.c.result.nullable is True
    assert {"payload", "result"} <= _json_column_names(table)


def test_approval_step_table_contract() -> None:
    table = ApprovalStepModel.__table__

    assert table.name == "task_approval_step"
    assert {
        "request_id",
        "step_no",
        "title",
        "candidate_ids",
        "status",
        "handler_id",
        "handler_name",
        "comment",
        "handled_time",
    } <= set(table.c.keys())
    assert table.c.status.default.arg == "pending"
    assert "candidate_ids" in _json_column_names(table)
    assert any(fk.target_fullname == "task_approval_request.id" for fk in table.c.request_id.foreign_keys)


def test_approval_event_table_contract() -> None:
    table = ApprovalEventModel.__table__

    assert table.name == "task_approval_event"
    assert {
        "request_id",
        "event",
        "operator_id",
        "operator_name",
        "comment",
    } <= set(table.c.keys())
    assert any(fk.target_fullname == "task_approval_request.id" for fk in table.c.request_id.foreign_keys)
