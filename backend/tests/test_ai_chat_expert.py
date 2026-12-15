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
