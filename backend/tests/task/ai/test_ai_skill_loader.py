"""数据库技能 → Agno SkillLoader 测试。"""

from types import SimpleNamespace

from app.modules.task.ai.management.skill_loader import DbSkillLoader


def test_db_skill_loader_maps_active_skills() -> None:
    rows = [
        SimpleNamespace(
            id=1,
            code="strict_format",
            name="固定格式",
            description="固定输出格式",
            instructions="回答必须以【结论】开头。",
            status=0,
            is_deleted=False,
        ),
        SimpleNamespace(
            id=2,
            code="disabled",
            name="停用",
            description=None,
            instructions="不应加载",
            status=1,
            is_deleted=False,
        ),
    ]
    skills = DbSkillLoader(rows).load()
    assert [item.name for item in skills] == ["strict_format"]
    assert skills[0].description == "固定输出格式"
    assert skills[0].source_path == "db://ai_skill_definition/strict_format"
