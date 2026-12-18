"""AI 编排/定时任务 handler 可见性边界。"""

from app.core.handler_registry import _HANDLERS, list_handlers


def test_ai_handlers_are_scoped() -> None:
    _HANDLERS.clear()
    cron_keys = {item["key"] for item in list_handlers()["items"]}
    orchestration_keys = {
        item["key"]
        for item in list_handlers(
            include_async=True, include_scheduled=False
        )["items"]
    }
    assert "ai_team_scheduled.run" in cron_keys
    assert "ai_team.run" not in cron_keys
    assert "ai_team.run" in orchestration_keys
    assert "ai.workflow.run" in orchestration_keys
    assert "ai.workflow.run" not in cron_keys
    assert "ai_team_scheduled.run" not in orchestration_keys
