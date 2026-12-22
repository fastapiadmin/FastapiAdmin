"""DBOS 运行时与触发方式约束。"""

from __future__ import annotations

import pytest

from app.common.enums import EnvironmentEnum
from app.config.setting import settings
from app.core.dbos import start_dbos, stop_dbos


def test_dbos_prod_requires_system_database(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.core.dbos as dbos_runtime

    monkeypatch.setattr(dbos_runtime, "_started", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", EnvironmentEnum.PROD)
    monkeypatch.setattr(settings, "DBOS_SYSTEM_DATABASE_URL", None)
    with pytest.raises(RuntimeError, match="DBOS_SYSTEM_DATABASE_URL"):
        start_dbos()


def test_dbos_rejects_non_cron_trigger() -> None:
    from app.core.exceptions import CustomException
    from app.modules.task.cronjob.node.service import _ensure_dbos_trigger

    _ensure_dbos_trigger("cron")
    _ensure_dbos_trigger(None)
    with pytest.raises(CustomException, match="只支持 cron"):
        _ensure_dbos_trigger("interval")


def test_dbos_dev_fallback_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", EnvironmentEnum.DEV)
    monkeypatch.setattr(settings, "DBOS_SYSTEM_DATABASE_URL", None)
    assert start_dbos() is True
    stop_dbos()


def test_start_dbos_async_adopts_main_loop_and_registers_queue_async(monkeypatch: pytest.MonkeyPatch) -> None:
    """DBOS 必须在主事件循环内 launch，队列注册也要走 async 接口。"""
    import asyncio

    import dbos

    from app.modules.task.orchestration import dbos_workflows

    class FakeDBOS:
        launched = False
        loop_at_launch = None
        queue_calls: list[tuple[tuple, dict]] = []

        def __init__(self, config: dict) -> None:
            self.config = config

        @classmethod
        def launch(cls) -> None:
            cls.launched = True
            cls.loop_at_launch = asyncio.get_running_loop()

        @classmethod
        def register_queue(cls, *args, **kwargs) -> None:
            raise AssertionError("运行中的事件循环内必须调用 register_queue_async")

        @classmethod
        async def register_queue_async(cls, *args, **kwargs) -> None:
            cls.queue_calls.append((args, kwargs))

    import app.core.dbos as dbos_runtime

    monkeypatch.setattr(dbos_runtime, "_started", False)
    monkeypatch.setattr(settings, "DBOS_SYSTEM_DATABASE_URL", "sqlite:///tmp/dbos-runtime-test.sqlite")
    monkeypatch.setattr(dbos, "DBOS", FakeDBOS)
    monkeypatch.setattr(dbos_workflows, "ensure_dbos_history_cleanup_schedule", lambda: None)

    seen_loops: list[asyncio.AbstractEventLoop] = []

    async def _run() -> bool:
        seen_loops.append(asyncio.get_running_loop())
        return await dbos_runtime.start_dbos_async()

    assert asyncio.run(_run()) is True
    assert FakeDBOS.launched is True
    assert FakeDBOS.loop_at_launch is seen_loops[0]
    assert len(FakeDBOS.queue_calls) == 1
    assert FakeDBOS.queue_calls[0][1]["worker_concurrency"] >= 1
    assert dbos_runtime._started is True
