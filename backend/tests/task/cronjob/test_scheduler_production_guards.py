"""定时调度生产化回归：校验、启停、同步与状态展示。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import app.core.database as database_mod
import app.modules.task.cronjob.node.dbos_schedules as schedules_mod
import app.modules.task.cronjob.node.service as node_mod
from app.core.exceptions import CustomException
from app.modules.task.cronjob.job.controller import CronJobRouter
from app.modules.task.cronjob.job.service import JobService
from app.modules.task.cronjob.node.service import NodeService, _validate_node_plan


@pytest.mark.parametrize("expr", ["* * * * * *", "*/1 * * * * *", "0/1 * * * * *", "0-59 * * * * *"])
def test_validate_node_plan_rejects_every_second(expr: str) -> None:
    with pytest.raises(ValueError, match="每秒"):
        _validate_node_plan("cron", expr)


@pytest.mark.parametrize("expr", ["0 * * * * *", "*/5 * * * * *", "*/5 * * * *", "0 0 4 * * ?"])
def test_validate_node_plan_allows_normal_schedules(expr: str) -> None:
    _validate_node_plan("cron", expr)


async def test_batch_enable_registers_with_target_status(monkeypatch: pytest.MonkeyPatch) -> None:
    node = SimpleNamespace(id=1, status=1, func="builtin:demo_handler.demo_handler")

    class C:
        async def get_obj_by_id_crud(self, **kw):
            return node if kw["id"] == 1 else None

        async def set(self, **kw):
            self.set_called = kw

    c = C()
    monkeypatch.setattr(node_mod, "NodeCRUD", lambda *a: c)
    registered = []
    monkeypatch.setattr(node_mod, "register_node_job", lambda obj: registered.append(obj.status))
    monkeypatch.setattr(node_mod, "unregister_node_job", lambda **kw: None)
    svc = NodeService.__new__(NodeService)
    svc.auth = object()
    svc.db = object()

    await svc.batch_set_status([1], 0)

    assert registered == [0]
    assert c.set_called["status"] == 0



async def test_delete_prevalidates_before_unregistering(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, object]] = []

    class C:
        async def get_obj_by_id_crud(self, **kw):
            return SimpleNamespace(id=kw["id"]) if kw["id"] == 1 else None

        async def delete_obj_crud(self, ids):
            calls.append(("delete", ids))

    monkeypatch.setattr(node_mod, "NodeCRUD", lambda *a: C())
    monkeypatch.setattr(node_mod, "unregister_node_job", lambda node_id: calls.append(("unregister", node_id)))
    service = NodeService.__new__(NodeService)
    service.auth = object()
    service.db = object()

    with pytest.raises(CustomException, match="不存在"):
        await service.delete([1, 2])

    assert calls == []


async def test_clear_does_not_remove_live_schedules(monkeypatch: pytest.MonkeyPatch) -> None:
    class C:
        def __init__(self) -> None:
            self.cleared = False

        async def get_obj_list_crud(self, **kw):
            return [SimpleNamespace(id=1)]

        async def clear_obj_crud(self):
            self.cleared = True

    c = C()
    monkeypatch.setattr(node_mod, "NodeCRUD", lambda *a: c)
    deleted = []
    monkeypatch.setattr(schedules_mod, "delete_node_schedule", lambda node_id: deleted.append(node_id))
    svc = NodeService.__new__(NodeService)
    svc.auth = object()
    svc.db = object()

    await svc.clear()

    assert c.cleared
    assert deleted == []


async def test_sync_all_removes_orphan_node_schedules(monkeypatch: pytest.MonkeyPatch) -> None:
    class _Result:
        def scalars(self):
            return self

        def all(self):
            return []

    class _Session:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def execute(self, stmt):
            return _Result()

    monkeypatch.setattr(database_mod, "async_db_session", lambda: _Session())
    deleted = []

    class FakeDBOS:
        @staticmethod
        def list_schedules():
            return [
                {"schedule_name": "node-7"},
                {"schedule_name": "node-8"},
                {"schedule_name": "dbos-history-cleanup"},
            ]

        @staticmethod
        def delete_schedule(name: str) -> None:
            deleted.append(name)

    monkeypatch.setattr(schedules_mod, "DBOS", FakeDBOS)

    assert await schedules_mod.sync_all_node_schedules() == 0
    assert set(deleted) == {"node-7", "node-8"}


def test_disabling_history_cleanup_removes_existing_schedule(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.task.orchestration.dbos_workflows as workflows_mod
    from app.config.setting import settings

    monkeypatch.setattr(settings, "DBOS_HISTORY_RETENTION_DAYS", 0)
    deleted = []
    applied = []

    class FakeDBOS:
        @staticmethod
        def delete_schedule(name: str) -> None:
            deleted.append(name)

        @staticmethod
        def apply_schedules(schedules) -> None:
            applied.append(schedules)

    monkeypatch.setattr(workflows_mod, "DBOS", FakeDBOS)

    workflows_mod.ensure_dbos_history_cleanup_schedule()

    assert deleted == ["dbos-history-cleanup"]
    assert applied == []


def test_context_can_mark_manual_trigger() -> None:
    node = SimpleNamespace(id=3, func="builtin:demo_handler.demo_handler", args="", kwargs="")

    assert schedules_mod._context(node)["trigger_type"] == "cron"
    assert schedules_mod._context(node, trigger_type="manual")["trigger_type"] == "manual"


def test_run_node_once_marks_manual_context(monkeypatch: pytest.MonkeyPatch) -> None:
    node = SimpleNamespace(id=3, func="builtin:demo_handler.demo_handler", args="", kwargs="")
    captured = []
    monkeypatch.setattr(node_mod.DBOS, "start_workflow", lambda *a, **kw: captured.append(a))

    node_mod.run_node_once(node)

    assert captured[0][2]["trigger_type"] == "manual"


async def test_scheduler_status_counts_only_node_schedules(monkeypatch: pytest.MonkeyPatch) -> None:
    import dbos

    from app.modules.task.cronjob.node import crud as node_crud_mod

    schedules = [
        {
            "schedule_name": "node-1",
            "schedule": "*/5 * * * *",
            "status": "ACTIVE",
            "context": {"func": "builtin:demo_handler.demo_handler"},
        },
        {
            "schedule_name": "node-2",
            "schedule": "*/5 * * * *",
            "status": "ACTIVE",
            "context": {"func": "builtin:missing"},
        },
        {
            "schedule_name": "dbos-history-cleanup",
            "schedule": "0 0 4 * * ?",
            "status": "ACTIVE",
            "context": {},
        },
    ]
    monkeypatch.setattr(dbos.DBOS, "list_schedules", lambda: schedules)

    class FakeNodeCRUD:
        def __init__(self, auth: object, db: object) -> None:
            pass

        async def get_obj_list_crud(self, **kwargs: object) -> list[SimpleNamespace]:
            return [
                SimpleNamespace(func="builtin:demo_handler.demo_handler"),
                SimpleNamespace(func="builtin:missing"),
            ]

    monkeypatch.setattr(node_crud_mod, "NodeCRUD", FakeNodeCRUD)
    status = await JobService(object(), object()).get_scheduler_status()

    assert status.is_running is True
    assert status.job_count == 2
    assert status.unschedulable_count == 1


def test_scheduler_jobs_filters_cleanup_and_hides_inactive_next_run(monkeypatch: pytest.MonkeyPatch) -> None:
    import dbos

    schedules = [
        {
            "schedule_name": "node-1",
            "schedule": "*/5 * * * *",
            "status": "PAUSED",
            "context": {"func": "builtin:demo_handler.demo_handler"},
        },
        {
            "schedule_name": "dbos-history-cleanup",
            "schedule": "0 0 4 * * ?",
            "status": "ACTIVE",
            "context": {},
        },
    ]
    monkeypatch.setattr(dbos.DBOS, "list_schedules", lambda: schedules)

    jobs = JobService.get_scheduler_jobs()

    assert [job.id for job in jobs] == ["node-1"]
    assert jobs[0].next_run_time is None


@pytest.mark.parametrize(
    "path",
    [
        "/cronjob/job/scheduler/jobs/clear",
        "/cronjob/job/scheduler/console",
        "/cronjob/job/task/pause/{job_id}",
        "/cronjob/job/task/resume/{job_id}",
        "/cronjob/job/task/run/{job_id}",
        "/cronjob/job/task/remove/{job_id}",
    ],
)
def test_legacy_scheduler_mutation_routes_removed(path: str) -> None:
    paths = {getattr(route, "path", "") for route in CronJobRouter.routes}

    assert path not in paths
    assert "/cronjob/job/scheduler/status" in paths
    assert "/cronjob/job/scheduler/jobs" in paths


def test_node_id_from_job_id_requires_node_prefix() -> None:
    from app.modules.ai.tools import write_tools

    assert write_tools._node_id_from_job_id("node-7") == 7
    for value in ("7", "job-7", "node-", "node-abc", "node--1"):
        with pytest.raises(ValueError, match="node-<节点ID>"):
            write_tools._node_id_from_job_id(value)


async def test_ai_job_controls_use_node_service(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.ai.tools import write_tools

    calls: list[tuple[str, object, object]] = []

    class FakeNodeService:
        def __init__(self, auth: object, db: object) -> None:
            pass

        async def detail(self, node_id: int) -> object:
            calls.append(("detail", node_id, None))
            return object()

        async def batch_set_status(self, node_ids: list[int], status: int) -> None:
            calls.append(("batch_set_status", node_ids, status))

    class FakeBegin:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeSession:
        def begin(self) -> FakeBegin:
            return FakeBegin()

    class FakeSessionContext:
        async def __aenter__(self) -> FakeSession:
            return FakeSession()

        async def __aexit__(self, *args: object) -> None:
            return None

    monkeypatch.setattr(write_tools, "NodeService", FakeNodeService)
    monkeypatch.setattr(write_tools, "async_db_session", FakeSessionContext)

    paused = await write_tools._pause_job(object(), {"job_id": "node-7"})
    resumed = await write_tools._resume_job(object(), {"job_id": "node-7"})

    assert paused == {"job_id": "node-7", "action": "pause", "status": "paused"}
    assert resumed == {"job_id": "node-7", "action": "resume", "status": "running"}
    assert calls == [
        ("detail", 7, None),
        ("batch_set_status", [7], 1),
        ("detail", 7, None),
        ("batch_set_status", [7], 0),
    ]


async def test_record_scheduled_node_run_persists_trigger_type(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.task.orchestration.dbos_workflows as workflows_mod

    class FakeBegin:
        async def __aenter__(self) -> None:
            return None

        async def __aexit__(self, *args: object) -> None:
            return None

    class FakeSession:
        def __init__(self) -> None:
            self.added: list[object] = []

        async def __aenter__(self) -> FakeSession:
            return self

        async def __aexit__(self, *args: object) -> None:
            return None

        def begin(self) -> FakeBegin:
            return FakeBegin()

        def add(self, obj: object) -> None:
            self.added.append(obj)

    session = FakeSession()
    monkeypatch.setattr(database_mod, "async_db_session", lambda: session)

    await workflows_mod.record_scheduled_node_run(node_id=3, status=2, result={"ok": True}, trigger_type="manual")
    await workflows_mod.record_scheduled_node_run(node_id=3, status=2, trigger_type="invalid")

    assert [job.trigger_type for job in session.added] == ["manual", "cron"]  # type: ignore[attr-defined]
