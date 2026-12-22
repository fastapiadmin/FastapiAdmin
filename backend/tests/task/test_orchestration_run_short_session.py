"""同步运行编排时，在等待 DBOS 前必须提交并释放请求数据库连接。"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

import app.modules.task.orchestration.service as service_module
from app.modules.task.orchestration import dbos_workflows
from app.modules.task.orchestration.service import OrchestrationService


@pytest.mark.asyncio
async def test_run_commits_before_waiting_for_dbos(monkeypatch: pytest.MonkeyPatch) -> None:
    events: list[str] = []

    class FakeDb:
        async def commit(self):
            events.append("commit")

        async def flush(self):
            events.append("flush")

        def add(self, obj):
            obj.id = 1
            events.append("add")

    class FakeGraph:
        nodes: list = []

        def model_dump(self):
            return {"nodes": [], "edges": []}

    row = SimpleNamespace(id=5, name="demo")
    service = OrchestrationService(SimpleNamespace(user=None, permissions=[], menu_ids=[]), FakeDb())  # type: ignore[arg-type]

    async def fake_get(id: int):
        return row

    service._get = fake_get  # type: ignore[method-assign]
    service._graph = lambda _row: FakeGraph()  # type: ignore[method-assign,return-value]
    monkeypatch.setattr(service_module, "validate_graph", lambda *a, **k: [])

    def fake_start(*a, **k):
        events.append("start")
        return "wf-1"

    def fake_wait(workflow_id: str):
        events.append("wait")
        return {
            "status": "success",
            "nodes": [],
            "logs": [],
            "error": None,
            "started_at": datetime.now(UTC),
            "ended_at": datetime.now(UTC),
            "duration_ms": 5,
        }

    async def fake_to_thread(fn, *args):
        events.append("to_thread")
        return fn(*args)

    monkeypatch.setattr(dbos_workflows, "start_canvas_run", fake_start)
    monkeypatch.setattr(dbos_workflows, "wait_canvas_run", fake_wait)
    monkeypatch.setattr(service_module.asyncio, "to_thread", fake_to_thread)

    result = await service.run(5)

    assert result.run_id == 1
    assert events.index("start") < events.index("commit") < events.index("to_thread") < events.index("wait")
