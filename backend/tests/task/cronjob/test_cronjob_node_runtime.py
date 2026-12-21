"""NodeService 运行时字段补充的批量查询回归测试。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import app.modules.task.cronjob.node.service as node_service_module
from app.modules.task.cronjob.node.schema import NodeOutSchema
from app.modules.task.cronjob.node.service import NodeService


async def test_enrich_runtime_batches_latest_job_queries(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [
        SimpleNamespace(job_id="1", status=2, created_time=None),
        SimpleNamespace(job_id="2", status=3, created_time=None),
    ]

    class Result:
        def scalars(self):
            return self

        def all(self):
            return rows

        def first(self):
            return rows[0] if rows else None

    class FakeDB:
        def __init__(self) -> None:
            self.execute_calls = 0

        async def execute(self, _stmt):
            self.execute_calls += 1
            return Result()

    fake_db = FakeDB()
    monkeypatch.setattr(node_service_module, "_dbos_schedules", lambda: {})
    monkeypatch.setattr(
        "app.core.handler_registry.describe_schedulability",
        lambda _func: (True, None),
    )

    service = NodeService.__new__(NodeService)
    service.auth = object()
    service.db = fake_db
    items = [
        NodeOutSchema(id=1, name="a", func="builtin:x", status=0),
        NodeOutSchema(id=2, name="b", func="builtin:x", status=0),
        NodeOutSchema(id=3, name="c", func="builtin:x", status=0),
    ]

    await service._enrich_runtime(items)

    assert fake_db.execute_calls == 1
    assert [item.last_run_status for item in items] == [2, 3, None]
