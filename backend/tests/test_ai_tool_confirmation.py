"""AI 写工具确认令牌回归。"""

from __future__ import annotations

import json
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

    async def scan_iter(self, match: str = "*", count: int = 50):
        for key in list(self.data):
            yield key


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


@pytest.mark.asyncio
async def test_pending_list_is_user_scoped(monkeypatch: pytest.MonkeyPatch) -> None:
    async def handler(auth, arguments):
        return {"id": 1}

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
    await write_tools.propose_tool(
        _auth(user_id=1), redis, "create_ticket", {"title": "用户一", "ticket_type": "bug"}
    )
    await write_tools.propose_tool(
        _auth(user_id=2), redis, "create_ticket", {"title": "用户二", "ticket_type": "bug"}
    )
    pending = await write_tools.list_pending_tools(_auth(user_id=1), redis)
    assert len(pending) == 1
    assert pending[0]["arguments"]["title"] == "用户一"


@pytest.mark.asyncio
async def test_update_ticket_status_proposal_summary() -> None:
    redis = _Redis()
    proposed = await write_tools.propose_tool(
        _auth(), redis, "update_ticket_status", {"ticket_id": 7, "status": 2}
    )
    assert proposed["tool_name"] == "update_ticket_status"
    assert "工单 #7" in proposed["summary"]
    assert "已完成" in proposed["summary"]


@pytest.mark.asyncio
async def test_add_ticket_comment_proposal_summary() -> None:
    redis = _Redis()
    proposed = await write_tools.propose_tool(
        _auth(), redis, "add_ticket_comment", {"ticket_id": 8, "content": "已收到，正在处理"}
    )
    assert proposed["tool_name"] == "add_ticket_comment"
    assert "工单 #8" in proposed["summary"]
    assert "已收到" in proposed["summary"]


@pytest.mark.asyncio
async def test_scheduler_control_proposal_summary() -> None:
    redis = _Redis()
    auth = _auth(permissions=["module_task:ai:chat:create", "module_task:cronjob:job:task"])
    paused = await write_tools.propose_tool(auth, redis, "pause_scheduled_job", {"job_id": "job-1"})
    assert paused["risk"] == "dangerous"
    assert "暂停定时任务 job-1" in paused["summary"]
    resumed = await write_tools.propose_tool(auth, redis, "resume_scheduled_job", {"job_id": "job-1"})
    assert "恢复定时任务 job-1" in resumed["summary"]


def test_all_write_handlers_are_async() -> None:
    import inspect

    for spec in write_tools.WRITE_TOOLS.values():
        assert inspect.iscoroutinefunction(spec.handler), f"{spec.name} handler must be async"


def test_proposal_tools_follow_tool_permissions() -> None:
    from app.modules.task.ai.tools.write_tools import build_proposal_tools

    class _Redis:
        pass

    ticket_only = _auth(permissions=["module_task:ai:chat:create"])
    names = {spec.name for spec in build_proposal_tools(ticket_only, _Redis())}
    assert "propose_create_ticket" in names
    assert "propose_pause_scheduled_job" not in names

    scheduler = _auth(
        permissions=["module_task:ai:chat:create", "module_task:cronjob:job:task"]
    )
    names = {spec.name for spec in build_proposal_tools(scheduler, _Redis())}
    assert "propose_pause_scheduled_job" in names
    assert "propose_resume_scheduled_job" in names


@pytest.mark.asyncio
async def test_proposal_stores_session_id() -> None:
    redis = _Redis()
    await write_tools.propose_tool(
        _auth(), redis, "create_ticket", {"title": "带会话"}, session_id="session-42"
    )
    raw = next(iter(redis.data.values()))
    payload = json.loads(raw)
    assert payload["session_id"] == "session-42"


def test_native_write_tools_require_confirmation() -> None:
    from app.modules.task.ai.tools.write_tools import build_native_tools

    tools = build_native_tools(_auth())
    names = {tool.name for tool in tools}
    assert "create_ticket" in names
    assert all(tool.requires_confirmation is True for tool in tools)
    assert "pause_scheduled_job" not in names
