"""定时 AI 处理器回归。"""

from __future__ import annotations

from typing import Any

import pytest

from app.config.setting import settings
from app.modules.task.cronjob.node.handlers import ai_task


class _Response:
    def __init__(self, data: dict[str, Any]) -> None:
        self._data = data

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict[str, Any]:
        return self._data


class _Client:
    last: dict[str, Any] = {}

    def __init__(self, timeout: int) -> None:
        self.timeout = timeout
        self.last = _Client.last = {"timeout": timeout}

    def __enter__(self) -> "_Client":
        return self

    def __exit__(self, *args: Any) -> bool:
        return False

    def post(self, url: str, headers: dict[str, str], json: dict[str, Any]) -> _Response:
        self.last.update({"url": url, "headers": headers, "json": json})
        return _Response({"choices": [{"message": {"content": "定时摘要"}}]})


def test_ai_prompt_handler_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "key", raising=False)
    monkeypatch.setattr(settings, "OPENAI_MODEL", "model-a", raising=False)
    monkeypatch.setattr(settings, "OPENAI_BASE_URL", "https://example.com/v1", raising=False)
    monkeypatch.setattr(ai_task.httpx, "Client", _Client)
    result = ai_task.prompt("生成摘要", system="你是助手", timeout=15)
    assert result == {"model": "model-a", "content": "定时摘要"}
    assert _Client.last["url"] == "https://example.com/v1/chat/completions"
    assert _Client.last["headers"]["Authorization"] == "Bearer key"
    assert _Client.last["json"]["messages"] == [
        {"role": "system", "content": "你是助手"},
        {"role": "user", "content": "生成摘要"},
    ]


def test_ai_prompt_handler_requires_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        ai_task.prompt("hello")
