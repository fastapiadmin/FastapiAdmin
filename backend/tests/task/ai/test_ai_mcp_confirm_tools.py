"""MCP 工具人工确认（requires_confirmation_tools）测试。"""

from __future__ import annotations

import sys
import types
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.modules.task.ai.management.schema import AiMcpCreateSchema


def _schema(**overrides) -> AiMcpCreateSchema:
    data: dict = {
        "name": "远程",
        "code": "remote",
        "transport": "streamable-http",
        "url": "https://example.invalid/mcp",
    }
    data.update(overrides)
    return AiMcpCreateSchema(**data)


def test_mcp_confirm_tools_must_be_in_allowlist() -> None:
    with pytest.raises(ValidationError):
        _schema(allowed_tools=["echo"], confirm_tools=["write"])
    row = _schema(allowed_tools=["echo", "write"], confirm_tools=["write"])
    assert row.confirm_tools == ["write"]


def test_mcp_confirm_tools_without_allowlist_accepted() -> None:
    assert _schema(confirm_tools=["write"]).confirm_tools == ["write"]


def test_mcp_out_schema_tolerates_null_confirm_tools() -> None:
    from app.modules.task.ai.management.schema import AiMcpOutSchema

    row = SimpleNamespace(
        id=1,
        uuid="u",
        name="远程",
        code="remote",
        description=None,
        transport="streamable-http",
        command=None,
        url="https://example.invalid/mcp",
        allowed_tools=["echo"],
        tool_permissions={},
        confirm_tools=None,
        timeout_seconds=10,
        status=0,
        created_time=None,
        updated_time=None,
        is_deleted=False,
        deleted_time=None,
    )
    assert AiMcpOutSchema.model_validate(row).confirm_tools == []


async def test_mcp_toolkit_passes_requires_confirmation_tools(monkeypatch) -> None:
    import app.core.database as database_module
    from app.modules.task.ai.chat.service import ChatService

    server = SimpleNamespace(
        id=1,
        code="mcp-demo",
        name="演示 MCP",
        transport="sse",
        command=None,
        url="https://example.invalid/mcp",
        allowed_tools=["allowed", "write"],
        tool_permissions={},
        confirm_tools=["write"],
        timeout_seconds=10,
        status=0,
        is_deleted=False,
    )

    class Result:
        def scalars(self):
            return self

        def all(self):
            return [server]

    class FakeDB:
        async def execute(self, _statement):
            return Result()

    @asynccontextmanager
    async def fake_db():
        yield FakeDB()

    class FakeMCPTools:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    fake_mcp_module = types.ModuleType("agno.tools.mcp")
    fake_mcp_module.MCPTools = FakeMCPTools
    monkeypatch.setitem(sys.modules, "agno.tools.mcp", fake_mcp_module)
    monkeypatch.setattr(database_module, "async_db_session", fake_db)
    monkeypatch.setattr(ChatService, "_permitted_mcp_tools", lambda _self, _server: ["allowed", "write"])

    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(
        permissions=["module_task:ai:chat:query", "module_task:ai:mcp:query"],
        user=SimpleNamespace(is_superuser=False),
    )
    svc.redis = None

    extensions = await svc._build_agent_extensions(None, "s", True, ["mcp-demo"])
    toolkit = extensions["mcp_toolkits"][0]
    assert toolkit.kwargs["requires_confirmation_tools"] == ["write"]
    assert toolkit.kwargs["include_tools"] == ["allowed", "write"]


async def test_mcp_toolkit_omits_requires_confirmation_when_unset(monkeypatch) -> None:
    import app.core.database as database_module
    from app.modules.task.ai.chat.service import ChatService

    server = SimpleNamespace(
        id=1,
        code="mcp-demo",
        name="演示 MCP",
        transport="sse",
        command=None,
        url="https://example.invalid/mcp",
        allowed_tools=["allowed"],
        tool_permissions={},
        confirm_tools=None,
        timeout_seconds=10,
        status=0,
        is_deleted=False,
    )

    class Result:
        def scalars(self):
            return self

        def all(self):
            return [server]

    class FakeDB:
        async def execute(self, _statement):
            return Result()

    @asynccontextmanager
    async def fake_db():
        yield FakeDB()

    class FakeMCPTools:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    fake_mcp_module = types.ModuleType("agno.tools.mcp")
    fake_mcp_module.MCPTools = FakeMCPTools
    monkeypatch.setitem(sys.modules, "agno.tools.mcp", fake_mcp_module)
    monkeypatch.setattr(database_module, "async_db_session", fake_db)
    monkeypatch.setattr(ChatService, "_permitted_mcp_tools", lambda _self, _server: ["allowed"])

    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(
        permissions=["module_task:ai:chat:query", "module_task:ai:mcp:query"],
        user=SimpleNamespace(is_superuser=False),
    )
    svc.redis = None

    extensions = await svc._build_agent_extensions(None, "s", True, ["mcp-demo"])
    assert "requires_confirmation_tools" not in extensions["mcp_toolkits"][0].kwargs


async def test_confirm_native_rebuilds_mcp_capabilities(monkeypatch) -> None:
    from agno.run.requirement import RunRequirement

    import app.modules.task.ai.chat.crud as chat_crud
    import app.modules.task.ai.chat.service as chat_service
    from app.modules.task.ai.tools import write_tools

    calls: dict = {}
    confirmed = []

    class FakeReq:
        def confirm(self):
            confirmed.append("confirmed")

    monkeypatch.setattr(RunRequirement, "from_dict", lambda _item: FakeReq())

    class FakeCrud:
        def __init__(self, _auth):
            self.db = object()

    monkeypatch.setattr(chat_crud, "ChatSessionCRUD", FakeCrud)

    kit = SimpleNamespace(tool_name_prefix="mcp_demo", include_tools=None, functions={"mcp_demo_write": object()})

    class FakeChatService:
        def __init__(self, auth, redis):
            self.auth = auth
            self.redis = redis

        async def _prepare_chat(self, crud, session_id, **kwargs):
            calls["prepare"] = (session_id, kwargs)
            return "project", {"code": "expert", "tool_keys": ["allowed_tool"]}, {
                "skills": "SKILLS",
                "mcp_tools": ["MCP_TOOL"],
                "mcp_toolkits": [kit],
                "tool_hooks": ["HOOK"],
            }

        def _chat_tools(self, enabled, session_id=None, allowed_tools=None, agent_code=None):
            calls["chat_tools"] = (enabled, session_id, allowed_tools, agent_code)
            return ["TOOL"]

        async def _close_mcp_toolkits(self, toolkits):
            calls["closed"] = toolkits

    monkeypatch.setattr(chat_service, "ChatService", FakeChatService)

    class FakeTeam:
        async def acontinue_run(self, **kwargs):
            calls["continue"] = kwargs
            tool = SimpleNamespace(tool_call_id="call", tool_name="mcp_demo_write", result="ok")
            return SimpleNamespace(status="COMPLETED", tools=[tool], content="继续完成")

    class FakeFactory:
        def create_agent(self, **kwargs):
            calls["create"] = kwargs
            return FakeTeam()

    monkeypatch.setattr(chat_service, "AgnoFactory", FakeFactory)

    class FakeRedis:
        def __init__(self):
            self.deleted = []

        async def delete(self, key):
            self.deleted.append(key)

    redis = FakeRedis()
    auth = SimpleNamespace(
        user=SimpleNamespace(id=7, username="u", is_superuser=False),
        permissions=["module_task:ai:chat:create"],
    )
    payload = {
        "session_id": "s1",
        "run_id": "run-1",
        "tool_name": "mcp_demo_write",
        "requirements": [{"tool_execution": {"tool_name": "mcp_demo_write", "tool_call_id": "call"}}],
        "model_config": None,
    }

    result = await write_tools._confirm_native(auth, redis, "run-1", payload)

    assert result["status"] == "success"
    assert result["result"] == "继续完成"
    assert confirmed == ["confirmed"]
    assert calls["chat_tools"] == (True, "s1", {"allowed_tool"}, "expert")
    create = calls["create"]
    assert create["tools"] == ["TOOL"]
    assert create["agent_tools"] == ["TOOL", "MCP_TOOL"]
    assert create["agent_skills"] == "SKILLS"
    assert create["agent_tool_hooks"] == ["HOOK"]
    assert create["mode"] == "project"
    assert create["agent_config"] == {"code": "expert", "tool_keys": ["allowed_tool"]}
    assert calls["closed"] == [kit]
    assert redis.deleted == ["ai:tool-confirm:run-1"]


def _pending_row(tool_name: str):
    from datetime import UTC, datetime, timedelta

    return SimpleNamespace(
        agno_run_id="run-1",
        user_id=1,
        tool_name=tool_name,
        arguments={"x": 1},
        requirements=[{"tool_execution": {"tool_name": tool_name}}],
        model_config=None,
        session_id="s1",
        status="pending",
        expires_at=datetime.now(UTC) + timedelta(seconds=300),
        resolved_at=None,
    )


async def _run_confirm_tool(monkeypatch, row):
    from contextlib import asynccontextmanager as acm

    import app.core.database as database_module
    import app.modules.task.ai.tools.audit as audit_module
    from app.modules.task.ai.tools import write_tools

    class Result:
        def scalar_one_or_none(self):
            return row

    class FakeDB:
        async def execute(self, _stmt):
            return Result()

        @acm
        async def begin(self):
            yield self

    db = FakeDB()

    @acm
    async def fake_session():
        yield db

    calls: dict = {}

    async def fake_confirm(_auth, _redis, _cid, payload):
        calls["payload"] = payload
        return {"tool_name": payload.get("tool_name"), "status": "success", "result": "ok"}

    async def fake_audit(*args, **kwargs):
        calls.setdefault("audit", []).append((args, kwargs))

    class FakeRedis:
        async def delete(self, _key):
            return None

    monkeypatch.setattr(database_module, "async_db_session", fake_session)
    monkeypatch.setattr(audit_module, "write_approval_audit", fake_audit)
    monkeypatch.setattr(write_tools, "_confirm_native", fake_confirm)
    auth = SimpleNamespace(user=SimpleNamespace(id=1, is_superuser=True), permissions=[])
    async def load(user_id):
        return auth

    monkeypatch.setattr("app.modules.task.ai.management.auth.load_auth_for_user", load)
    try:
        return await write_tools.confirm_tool(auth, FakeRedis(), "run-1"), calls, row
    except Exception as exc:  # noqa: BLE001 - 测试要把异常当结果断言
        return exc, calls, row


async def test_confirm_tool_accepts_mcp_tool_name(monkeypatch) -> None:
    result, calls, row = await _run_confirm_tool(monkeypatch, _pending_row("mcp_demo_write"))
    assert isinstance(result, dict)
    assert result["status"] == "success"
    assert calls["payload"]["tool_name"] == "mcp_demo_write"
    assert row.status == "approved"


async def test_confirm_tool_rejects_unknown_tool_name(monkeypatch) -> None:
    result, _calls, row = await _run_confirm_tool(monkeypatch, _pending_row("not_a_tool"))
    assert isinstance(result, PermissionError)
    assert row.status == "rejected"
