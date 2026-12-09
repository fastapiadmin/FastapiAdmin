"""Agno ReliabilityEval 质量门禁。"""

from __future__ import annotations

from typing import Any

from agno.eval.reliability import ReliabilityEval, ReliabilityResult


def evaluate_tool_selection(
    team_response: Any,
    expected_tool_calls: list[str],
) -> ReliabilityResult:
    """检查 Team 实际调用的工具是否覆盖期望工具。"""
    result = ReliabilityEval(
        team_response=team_response,
        expected_tool_calls=expected_tool_calls,
        telemetry=False,
    ).run()
    if result is None:
        raise RuntimeError("ReliabilityEval 未返回结果")
    return result
