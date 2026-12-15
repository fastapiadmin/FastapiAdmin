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
