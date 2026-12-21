"""AI Workflow 顺序执行的重试与失败继续。"""

from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest

from app.modules.ai.management.service import AiWorkflowService


class _DB:
    def __init__(self, workflow):
        self.workflow = workflow

    async def execute(self, *args, **kwargs):
        return SimpleNamespace(scalar_one_or_none=lambda: self.workflow)


class _Team:
    calls: list[str] = []
    failures: dict[str, int] = {}

    def __init__(self, auth, db):
        pass

    async def run_by_code(self, code, message, session_id, redis):
        _Team.calls.append(code)
        left = _Team.failures.get(code, 0)
        if left:
            _Team.failures[code] = left - 1
            raise RuntimeError("temporary")
        return {"content": f"{code}:{message}"}


def _workflow(steps):
    return SimpleNamespace(
        code="demo",
        status=0,
        steps=steps,
        is_deleted=False,
    )


@pytest.mark.asyncio
async def test_workflow_retries_step(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {"a": 2}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"team_code": "a", "retry": 2},
    ])))
    result = await service.run_by_code("demo", "go")
    assert result["steps"][0]["attempts"] == 3
    assert result["steps"][0]["status"] == "success"
    assert _Team.calls == ["a", "a", "a"]


@pytest.mark.asyncio
async def test_workflow_can_continue_after_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {"a": 1}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"team_code": "a", "continue_on_error": True},
        {"team_code": "b"},
    ])))
    result = await service.run_by_code("demo", "go")
    assert result["status"] == "partial"
    assert result["steps"][0]["status"] == "failed"
    assert result["steps"][1]["status"] == "success"
    assert _Team.calls == ["a", "b"]


def test_workflow_condition_matching() -> None:
    assert AiWorkflowService._should_run_step({}, "磁盘 90%")
    assert AiWorkflowService._should_run_step({"condition": {"contains": "磁盘"}}, "磁盘 90%")
    assert not AiWorkflowService._should_run_step({"condition": {"contains": "内存"}}, "磁盘 90%")
    assert not AiWorkflowService._should_run_step({"condition": {"not_contains": "磁盘"}}, "磁盘 90%")
    assert AiWorkflowService._should_run_step({"condition": {"equals": "磁盘 90%"}}, "磁盘 90%")


@pytest.mark.asyncio
async def test_workflow_skips_condition(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"team_code": "a", "condition": {"contains": "不会命中"}},
    ])))
    result = await service.run_by_code("demo", "go")
    assert result["steps"][0]["status"] == "skipped"
    assert _Team.calls == []


@pytest.mark.asyncio
async def test_workflow_native_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"type": "loop", "team_code": "a", "max_iterations": 3},
    ])))
    result = await service.run_by_code("demo", "go")
    assert result["steps"][0]["status"] == "success"
    assert len(_Team.calls) == 3


@pytest.mark.asyncio
async def test_workflow_native_router(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {
            "type": "router",
            "choices": [
                {"team_code": "billing", "when": {"contains": "账单"}},
                {"team_code": "support", "when": {"contains": "故障"}},
            ],
            "default": {"team_code": "fallback"},
        },
    ])))
    result = await service.run_by_code("demo", "帮我查账单")
    assert result["steps"][0]["status"] == "success"
    assert _Team.calls == ["billing"]


@pytest.mark.asyncio
async def test_workflow_native_parallel(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"type": "parallel", "team_codes": ["a", "b"], "message": "巡检"},
    ])))
    result = await service.run_by_code("demo", "go")
    assert result["steps"][0]["status"] == "success"
    assert sorted(_Team.calls) == ["a", "b"]
    branches = result["steps"][0]["branches"]
    assert {branch["team_code"] for branch in branches} == {"a", "b"}
    assert all(branch["status"] == "success" for branch in branches)


@pytest.mark.asyncio
async def test_workflow_parallel_aggregates_for_next_step(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    _Team.calls = []
    _Team.failures = {}
    monkeypatch.setattr(mod, "AiTeamService", _Team)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"type": "parallel", "team_codes": ["a", "b"], "message": "巡检"},
        {"team_code": "after"},
    ])))
    result = await service.run_by_code("demo", "go")
    assert sorted(_Team.calls) == ["a", "after", "b"]
    assert "a:巡检" in result["steps"][1]["content"]
    assert "b:巡检" in result["steps"][1]["content"]


@pytest.mark.asyncio
async def test_workflow_parallel_branches_respect_concurrency_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.ai.management.service as mod

    monkeypatch.setattr(mod.settings, "AI_WORKFLOW_PARALLEL_MAX_CONCURRENCY", 1)
    active = 0
    max_active = 0

    class _SlowTeam:
        def __init__(self, auth, db):
            pass

        async def run_by_code(self, code, message, session_id, redis):
            nonlocal active, max_active
            active += 1
            max_active = max(max_active, active)
            try:
                await asyncio.sleep(0.02)
                return {"content": f"{code}:{message}"}
            finally:
                active -= 1

    monkeypatch.setattr(mod, "AiTeamService", _SlowTeam)
    service = AiWorkflowService(SimpleNamespace(), _DB(_workflow([
        {"type": "parallel", "team_codes": ["a", "b", "c"], "message": "巡检"},
    ])))

    result = await service.run_by_code("demo", "go")

    assert result["steps"][0]["status"] == "success"
    assert max_active == 1
