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
    svc.auth.permissions = ["module_task:ai:skill:query"]
    for profile in (None, {"skill_codes": [skill.code]}):
        selected = await svc._build_agent_extensions(profile, "s", False, extra_skill_codes=[skill.code])
        member = AgnoFactory().create_agent(
            user_id="u", team_id="default", session_id="s", db=None, agent_skills=selected["skills"]
        ).members[0]
        assert member.skills.get_skill_names() == [skill.code]
        assert member.skills.get_skill(skill.code).instructions == skill.instructions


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
    import sys
    import types
    from contextlib import asynccontextmanager
    from types import SimpleNamespace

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
        permissions=["module_task:ai:chat:query", "module_task:ai:mcp:query"],
        user=SimpleNamespace(is_superuser=False),
    )
    svc.redis = None

    query = ChatQuerySchema(message="hi", mcp_server_codes=["mcp-demo"])
    assert query.mcp_server_codes == ["mcp-demo"]

    extensions = await svc._build_agent_extensions(None, "s", True, query.mcp_server_codes)
    assert len(extensions["mcp_tools"]) == 1
    assert extensions["mcp_toolkits"][0].kwargs["tool_name_prefix"] == "mcp_mcp-demo"
    assert extensions["tool_hooks"]

    merged = await svc._build_agent_extensions({"mcp_server_codes": [server.code]}, "s", True, [server.code])
    assert len(merged["mcp_tools"]) == 1


async def test_explicit_capabilities_require_separate_permissions() -> None:
    from types import SimpleNamespace

    import pytest
    from pydantic import ValidationError

    from app.core.exceptions import CustomException
    from app.modules.task.ai.chat.schema import AiChatRequestSchema, ChatQuerySchema
    from app.modules.task.ai.chat.service import ChatService

    for schema in (AiChatRequestSchema, ChatQuerySchema):
        with pytest.raises(ValidationError):
            schema(message="hi", skill_codes=[" "])
        with pytest.raises(ValidationError):
            schema(message="hi", mcp_server_codes=["a" * 65])
    auth = SimpleNamespace(user=SimpleNamespace(is_superuser=False), permissions=["module_task:ai:mcp:query"])
    svc = ChatService(auth)
    with pytest.raises(CustomException) as exc:
        await svc._build_agent_extensions(None, "s", True, [], ["skill"])
    assert exc.value.code == 403
    auth.permissions = ["module_task:ai:skill:query"]
    with pytest.raises(CustomException) as exc:
        await svc._build_agent_extensions(None, "s", True, ["server"], [])
    assert exc.value.code == 403


async def test_chat_selection_agno_roundtrip(tmp_path, monkeypatch) -> None:
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    import pytest
    from agno.db.sqlite import AsyncSqliteDb

    from app.core.exceptions import CustomException
    from app.modules.task.ai.chat import crud
    from app.modules.task.ai.chat.schema import ChatQuerySchema, ChatSessionCreateSchema
    from app.modules.task.ai.chat.service import ChatService

    db = AsyncSqliteDb(db_file=str(tmp_path / "chat.db"))
    monkeypatch.setattr(crud, "_get_agno_db", lambda: db)
    auth = SimpleNamespace(user=SimpleNamespace(username="alice", is_superuser=False), permissions=[])
    svc = ChatService(auth)
    await db._create_all_tables()
    try:
        sid = (await svc.create(ChatSessionCreateSchema(title="测试"))).session_id
        config = {"code": "expert", "name": "专家", "skill_codes": ["base"], "mcp_server_codes": ["auto"]}
        monkeypatch.setattr(svc, "_load_agent_config", AsyncMock(return_value=config))
        build = AsyncMock(return_value={"mcp_toolkits": [], "mcp_tools": [], "skills": None, "tool_hooks": []})
        monkeypatch.setattr(svc, "_build_agent_extensions", build)
        calls = []

        def factory(self, **kwargs):
            calls.append(kwargs["mode"])
            return SimpleNamespace(arun=lambda **kw: stream() if kw.get("stream") else reply())

        async def stream():
            yield SimpleNamespace(content="ok")

        async def reply():
            return SimpleNamespace(content="ok")

        original = AgnoFactory().create_agent
        with monkeypatch.context() as patch:
            patch.setattr(AgnoFactory, "create_agent", factory)
            query = ChatQuerySchema(message="hi", session_id=sid, agent_code="expert", mode="ops",
                                    skill_codes=["a", "a"], mcp_server_codes=["b", "b"])
            assert [chunk async for chunk in svc.chat_query(query)] == ["ok"]
            await svc.chat_non_stream("hi", sid)
            assert calls == ["ops", "ops"]
            build.assert_awaited_with(config, sid, False, ["b"], ["a"])
            team = original(user_id="alice", team_id="default", session_id=sid, db=db)
            session = await team.aget_session(session_id=sid, user_id="alice")
            await team.asave_session(session)
            detail = await svc.get_session(sid)
            assert (detail.title, detail.mode, detail.skill_codes, detail.mcp_server_codes) == ("测试", "ops", ["a"], ["b"])
            assert detail.agent_code == "expert"
            await svc.chat_non_stream("hi", sid, skill_codes=[], mcp_server_codes=[])
            detail = await svc.get_session(sid)
            assert detail.skill_codes == detail.mcp_server_codes == []
            auth.user.username = "bob"
            with pytest.raises(CustomException):
                await svc.chat_non_stream("hi", sid, mode="project")
    finally:
        await db.db_engine.dispose()
