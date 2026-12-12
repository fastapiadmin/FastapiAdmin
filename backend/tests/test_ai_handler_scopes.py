"""AI 编排/定时任务 handler 可见性边界。"""

from app.core.ap_scheduler import SchedulerUtil


def test_ai_handlers_are_scoped() -> None:
    SchedulerUtil._builtin_handlers.clear()
    cron_keys = {item["key"] for item in SchedulerUtil.list_builtin_handlers()["items"]}
    orchestration_keys = {
        item["key"]
        for item in SchedulerUtil.list_builtin_handlers(
            include_async=True, include_scheduled=False
        )["items"]
    }
    assert "ai_team_scheduled.run" in cron_keys
    assert "ai_team.run" not in cron_keys
    assert "ai_team.run" in orchestration_keys
    assert "ai.workflow.run" in orchestration_keys
    assert "ai.workflow.run" not in cron_keys
    assert "ai_team_scheduled.run" not in orchestration_keys
