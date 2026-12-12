"""原生 Agno Tool Approval 索引测试。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.modules.task.ai.tools import write_tools


class _Redis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = value

    async def get(self, key: str):
        return self.data.get(key)

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)

    async def scan_iter(self, match: str = "*", count: int = 50):
        for key in list(self.data):
            yield key


def _auth(user_id: int = 1):
    return SimpleNamespace(
        user=SimpleNamespace(id=user_id, is_superuser=False),
        permissions=["module_task:ai:chat:create"],
    )


def test_native_write_tools_require_confirmation() -> None:
    tools = write_tools.build_native_tools(_auth())
    names = {tool.name for tool in tools}
    assert "create_ticket" in names
    assert all(tool.requires_confirmation is True for tool in tools)
    assert "pause_scheduled_job" not in names


@pytest.mark.asyncio
async def test_native_pause_index_is_user_scoped() -> None:
    redis = _Redis()
    requirement = SimpleNamespace(
        tool_execution=SimpleNamespace(
            tool_name="create_ticket",
            tool_args={"title": "演示"},
        ),
        to_dict=lambda: {"tool_name": "create_ticket"},
    )
    assert await write_tools.save_paused_approval(
        redis, _auth(1), "run-1", "session-1", [requirement]
    )
    pending = await write_tools.list_pending_tools(_auth(1), redis)
    assert pending and pending[0]["tool_name"] == "create_ticket"
    assert await write_tools.list_pending_tools(_auth(2), redis) == []
