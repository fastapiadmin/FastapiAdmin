"""AI 智能体中心 Schema 测试。"""

import pytest
from pydantic import ValidationError

from app.modules.task.ai.management.schema import (
    AiAgentCreateSchema,
    AiSkillCreateSchema,
    AiTeamCreateSchema,
)


def test_code_validation() -> None:
    assert AiAgentCreateSchema(name="运维", code="ops_helper").code == "ops_helper"
    with pytest.raises(ValidationError):
        AiAgentCreateSchema(name="运维", code="Ops-Helper")


def test_planning_forces_tasks_mode() -> None:
    team = AiTeamCreateSchema(name="巡检", code="inspect_team", enable_planning=True)
    assert team.mode == "tasks"


def test_skill_requires_instructions() -> None:
    with pytest.raises(ValidationError):
        AiSkillCreateSchema(name="技能", code="skill_a", instructions="")
