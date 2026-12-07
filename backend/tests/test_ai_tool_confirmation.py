"""AI 写工具确认令牌回归。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.modules.system.ticket.schema import TicketCreateSchema
from app.modules.task.ai.tools import write_tools


class _Redis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def set(self, key: str, value: str, ex: int | None = None) -> None:
        self.data[key] = value

    async def get(self, key: str) -> str | None:
        return self.data.get(key)

    async def delete(self, key: str) -> None:
        self.data.pop(key, None)


def _auth(user_id: int = 1, permissions: list[str] | None = None):
    return SimpleNamespace(
        user=SimpleNamespace(id=user_id, is_superuser=False),
        permissions=(
            ["module_task:ai:chat:create"] if permissions is None else permissions
        ),
    )


@pytest.mark.asyncio
async def test_propose_then_confirm_executes_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, Any]] = []

    async def handler(auth, arguments):
        calls.append(arguments)
        return {"id": 99, "title": arguments["title"]}

    monkeypatch.setitem(
        write_tools.WRITE_TOOLS,
        "create_ticket",
        write_tools.WriteToolSpec(
            name="create_ticket",
            description="test",
            permission="module_task:ai:chat:create",
            risk="write",
            input_schema=TicketCreateSchema,
            handler=handler,
        ),
    )
    redis = _Redis()
    proposed = await write_tools.propose_tool(
        _auth(), redis, "create_ticket", {"title": "演示工单", "ticket_type": "bug"}
    )
    assert proposed["requires_confirmation"] is True
    assert calls == []

    result = await write_tools.confirm_tool(_auth(), redis, proposed["confirmation_id"])
    assert result["result"]["id"] == 99
    assert calls and calls[0]["title"] == "演示工单"

    with pytest.raises(ValueError, match="过期"):
        await write_tools.confirm_tool(_auth(), redis, proposed["confirmation_id"])


@pytest.mark.asyncio
async def test_confirmation_is_user_bound() -> None:
    redis = _Redis()
    proposed = await write_tools.propose_tool(
        _auth(user_id=1), redis, "create_ticket", {"title": "x", "ticket_type": "other"}
    )
    with pytest.raises(PermissionError):
        await write_tools.confirm_tool(_auth(user_id=2), redis, proposed["confirmation_id"])


@pytest.mark.asyncio
async def test_propose_requires_permission() -> None:
    with pytest.raises(PermissionError):
        await write_tools.propose_tool(
            _auth(permissions=[]), _Redis(), "create_ticket", {"title": "x", "ticket_type": "bug"}
        )
