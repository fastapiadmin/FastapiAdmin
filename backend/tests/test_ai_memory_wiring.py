"""Agno 记忆/摘要/压缩运行时开关接线测试。"""

from app.utils.ai_factory import AgnoFactory


def test_agno_memory_and_summary_flags_wired() -> None:
    team = AgnoFactory().create_agent(
        user_id="u",
        team_id="t",
        session_id="s",
        db=None,
        tools=[],
    )
    assert team.update_memory_on_run is True
    assert team.add_memories_to_context is True
    assert team.enable_session_summaries is True
    assert team.add_session_summary_to_context is True
    assert team.compress_tool_results is True


def test_agno_runtime_flags_can_be_overridden() -> None:
    team = AgnoFactory().create_agent(
        user_id="u",
        team_id="t",
        session_id="s",
        db=None,
        tools=[],
        enable_memory=False,
        enable_session_summary=False,
        enable_tool_compression=False,
    )
    assert team.update_memory_on_run is False
    assert team.enable_session_summaries is False
    assert team.compress_tool_results is False
