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
