"""启动/关闭控制台面板渲染。"""

from __future__ import annotations

from io import StringIO

import pytest
from rich.console import Console

import app.utils.console as console_mod


def test_console_start_ready(monkeypatch: pytest.MonkeyPatch) -> None:
    printed = []
    monkeypatch.setattr(console_mod, "console", type("C", (), {"print": staticmethod(lambda x: printed.append(x))})())
    console_mod.console_start("127.0.0.1", 8000, True, database_type="postgres", database_ready=True, redis_ready=True, scheduler_ready=True)
    assert printed


def test_console_start_failed(monkeypatch: pytest.MonkeyPatch) -> None:
    printed = []
    monkeypatch.setattr(console_mod, "console", type("C", (), {"print": staticmethod(lambda x: printed.append(x))})())
    console_mod.console_start("0.0.0.0", 80, False, database_type=None, database_ready=False, redis_ready=None, scheduler_ready=False)
    assert printed


def test_console_end(monkeypatch: pytest.MonkeyPatch) -> None:
    printed = []
    monkeypatch.setattr(console_mod, "console", type("C", (), {"print": staticmethod(lambda x: printed.append(x))})())
    console_mod.console_end()
    assert printed


def test_console_start_prints_docs_url_without_proxy_prefix(monkeypatch: pytest.MonkeyPatch) -> None:
    output = StringIO()
    monkeypatch.setattr(console_mod, "console", Console(file=output, width=200, color_system=None))

    console_mod.console_start(
        "127.0.0.1",
        8000,
        True,
        database_type="postgres",
        database_ready=True,
        redis_ready=True,
        scheduler_ready=True,
    )

    text = output.getvalue()
    assert "http://127.0.0.1:8000/docs" in text
    assert "http://127.0.0.1:8000/api/v1/docs" not in text
