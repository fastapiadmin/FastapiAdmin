"""AI 工作台专家选择的后端配置测试。"""

from app.utils.ai_factory import AgnoFactory


def test_factory_accepts_custom_expert_profile() -> None:
    team = AgnoFactory().create_agent(
        user_id="u",
        team_id="default",
        session_id="s",
        db=None,
        tools=[],
        agent_config={
            "code": "project_dev_assistant",
            "name": "项目开发助手",
            "description": "开发助手",
            "instructions": "只处理项目开发问题。",
            "tool_keys": ["list_menus"],
        },
    )

    assert team.members[0].name == "项目开发助手"
    assert team.members[0].description == "开发助手"
    assert any("只处理项目开发问题" in str(instruction) for instruction in team.instructions)


async def test_chat_session_agent_binding_roundtrip() -> None:
    from types import SimpleNamespace

    from agno.db.base import SessionType

    from app.modules.task.ai.chat.crud import ChatSessionCRUD

    class FakeDB:
        def __init__(self) -> None:
            self.session = SimpleNamespace(session_data={"session_name": "任务"})

        async def get_session(self, **_kwargs):
            return self.session

        async def upsert_session(self, session):
            self.session = session
            return session

    crud = ChatSessionCRUD.__new__(ChatSessionCRUD)
    crud.user_id = "u"
    crud.team_id = "default"
    crud.SESSION_TYPE = SessionType.TEAM
    crud.db = FakeDB()

    await crud.set_agent("s", "project_dev_assistant", "项目开发助手")
    assert await crud.get_agent("s") == ("project_dev_assistant", "项目开发助手")
    assert crud.db.session.session_data["session_name"] == "任务"

    await crud.set_agent("s", None, None)
    assert await crud.get_agent("s") == (None, None)
    assert crud.db.session.session_data["session_name"] == "任务"


async def test_chat_expert_extensions_empty_without_agent() -> None:
    from types import SimpleNamespace

    from app.modules.task.ai.chat.service import ChatService

    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(permissions=[], user=SimpleNamespace(is_superuser=False))
    svc.redis = None

    extensions = await svc._build_agent_extensions(None, "s", True)
    assert extensions == {
        "skills": None,
        "mcp_tools": [],
        "mcp_toolkits": [],
        "tool_hooks": [],
    }


async def test_chat_expert_loads_skills(monkeypatch) -> None:
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    import app.core.database as database_module
    from app.modules.task.ai.chat.service import ChatService

    skill = SimpleNamespace(
        id=1,
        code="skill1",
        name="项目技能",
        description="技能说明",
        instructions="按项目规范执行",
        status=0,
        is_deleted=False,
    )

    class Result:
        def scalars(self):
            return self

        def all(self):
            return [skill]

    class FakeDB:
        async def execute(self, _statement):
            return Result()

    @asynccontextmanager
    async def fake_db():
        yield FakeDB()

    monkeypatch.setattr(database_module, "async_db_session", fake_db)
    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(permissions=[], user=SimpleNamespace(is_superuser=False))
    svc.redis = None

    extensions = await svc._build_agent_extensions(
        {"skill_codes": ["skill1"], "mcp_server_codes": []},
        "s",
        False,
    )
    assert extensions["skills"] is not None
    assert extensions["mcp_tools"] == []


def test_chat_expert_mcp_tool_permission_filter() -> None:
    from types import SimpleNamespace

    from app.modules.task.ai.chat.service import ChatService

    svc = ChatService.__new__(ChatService)
    svc.auth = SimpleNamespace(permissions=["module_task:ai:chat:query"], user=SimpleNamespace(is_superuser=False))
    server = SimpleNamespace(
        allowed_tools=["allowed", "denied"],
        tool_permissions={
            "allowed": "module_task:ai:chat:query",
            "denied": "module_system:user:query",
        },
    )
    assert svc._permitted_mcp_tools(server) == ["allowed"]


async def test_chat_query_explicit_mcp_selection_without_agent(monkeypatch) -> None:
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

    import sys
    import types

    import app.core.database as database_module
    from app.modules.task.ai.chat.schema import ChatQuerySchema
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
        permissions=["module_task:ai:chat:query"],
        user=SimpleNamespace(is_superuser=False),
    )
    svc.redis = None

    query = ChatQuerySchema(message="hi", mcp_server_codes=["mcp-demo"])
    assert query.mcp_server_codes == ["mcp-demo"]

    extensions = await svc._build_agent_extensions(None, "s", True, query.mcp_server_codes)
    assert len(extensions["mcp_tools"]) == 1
    assert extensions["mcp_toolkits"][0].kwargs["tool_name_prefix"] == "mcp_mcp-demo"
    assert extensions["tool_hooks"]
