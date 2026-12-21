"""把数据库技能适配成 Agno Skills。"""

from __future__ import annotations

from agno.skills import Skill
from agno.skills.loaders.base import SkillLoader

from .model import AiSkillModel


class DbSkillLoader(SkillLoader):
    """从 ai_skill_definition 记录构造 Agno Skill，不依赖文件系统。"""

    def __init__(self, skills: list[AiSkillModel]) -> None:
        self.skills = skills

    def load(self) -> list[Skill]:
        return [
            Skill(
                name=skill.code,
                description=skill.description or skill.name,
                instructions=skill.instructions,
                source_path=f"db://ai_skill_definition/{skill.code}",
                metadata={"source": "fastapiadmin", "skill_id": skill.id},
            )
            for skill in self.skills
            if skill.status == 0 and not skill.is_deleted
        ]
