"""定时 AI 处理器回归。"""

from __future__ import annotations

from typing import Any

import pytest

from app.config.setting import settings
from app.modules.task.cronjob.node.handlers import ai_task


class _Run:
    content = "定时摘要"


class _Agent:
    """替身：记录 Agno Agent 的构造参数与输入，不触网。"""

    calls: list[dict[str, Any]] = []

    def __init__(self, **kwargs: Any) -> None:
        self.kwargs = kwargs

    async def arun(self, input: str) -> _Run:
        _Agent.calls.append({"kwargs": self.kwargs, "input": input})
        return _Run()


@pytest.fixture()
def agno_agent(monkeypatch: pytest.MonkeyPatch) -> type[_Agent]:
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "key", raising=False)
    monkeypatch.setattr(settings, "OPENAI_MODEL", "model-a", raising=False)
    monkeypatch.setattr(settings, "OPENAI_BASE_URL", "https://example.com/v1", raising=False)
    monkeypatch.setattr("agno.agent.Agent", _Agent)
    _Agent.calls.clear()
    return _Agent


def test_ai_prompt_handler_uses_agno_agent(agno_agent: type[_Agent]) -> None:
    result = ai_task.prompt("生成摘要", system="你是助手", timeout=15)
    assert result == {"model": "model-a", "content": "定时摘要"}
    call = agno_agent.calls[-1]
    assert call["input"] == "生成摘要"
    assert call["kwargs"]["instructions"] == "你是助手"
    model = call["kwargs"]["model"]
    assert model.id == "model-a"
    assert model.timeout == 15.0


def test_ai_prompt_handler_without_system_prompt(agno_agent: type[_Agent]) -> None:
    result = ai_task.prompt("生成摘要")
    assert result == {"model": "model-a", "content": "定时摘要"}
    call = agno_agent.calls[-1]
    assert call["kwargs"]["instructions"] is None
    assert call["kwargs"]["model"].timeout == 60.0


def test_ai_prompt_handler_clamps_timeout(agno_agent: type[_Agent]) -> None:
    ai_task.prompt("生成摘要", timeout=999)
    assert agno_agent.calls[-1]["kwargs"]["model"].timeout == 120.0


def test_ai_prompt_handler_rejects_empty_content(
    agno_agent: type[_Agent], monkeypatch: pytest.MonkeyPatch
) -> None:
    class _EmptyRun:
        content = " "

    async def _empty(self: _Agent, input: str) -> _EmptyRun:
        return _EmptyRun()

    monkeypatch.setattr(agno_agent, "arun", _empty)
    with pytest.raises(ValueError, match="未返回有效内容"):
        ai_task.prompt("hello")


def test_ai_prompt_handler_requires_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        ai_task.prompt("hello")


def test_ai_prompt_handler_requires_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OPENAI_API_KEY", "key", raising=False)
    monkeypatch.setattr(settings, "OPENAI_MODEL", "", raising=False)
    with pytest.raises(ValueError, match="OPENAI_MODEL"):
        ai_task.prompt("hello")
