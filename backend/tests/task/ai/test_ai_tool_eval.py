"""Agno 工具选择质量门禁测试。"""

from agno.models.message import Message
from agno.models.response import ToolExecution
from agno.run.team import TeamRunOutput

from app.modules.task.ai.ops.eval import evaluate_tool_selection


def _response(tool_name: str) -> TeamRunOutput:
    message = Message(
        role="assistant",
        content="",
        tool_calls=[
            {
                "id": "call-1",
                "type": "function",
                "function": {"name": tool_name, "arguments": "{}"},
            }
        ],
    )
    return TeamRunOutput(
        content="ok",
        messages=[message],
        tools=[ToolExecution(tool_name=tool_name, tool_args={}, result="ok")],
        member_responses=[],
    )


def test_eval_passes_when_expected_tool_is_called() -> None:
    result = evaluate_tool_selection(_response("list_roles"), ["list_roles"])
    assert result.eval_status == "PASSED"
    assert result.passed_tool_calls == ["list_roles"]


def test_eval_fails_when_tool_is_not_called() -> None:
    result = evaluate_tool_selection(_response("list_users"), ["list_roles"])
    assert result.eval_status == "FAILED"
    assert result.passed_tool_calls == []
