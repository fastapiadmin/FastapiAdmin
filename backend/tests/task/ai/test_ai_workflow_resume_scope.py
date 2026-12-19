"""AI Workflow resume：只能恢复当前数据范围内且参数匹配的暂停记录。"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.database import async_db_session
from app.modules.system.user.model import UserModel
from app.modules.task.ai.management.model import AiWorkflowModel, AiWorkflowRunModel
from app.modules.task.ai.management.service import AiWorkflowService


async def _admin_auth() -> AuthSchema:
    async with async_db_session() as db:
        admin = (await db.execute(select(UserModel).where(UserModel.username == "admin"))).scalar_one()
        return AuthSchema(user=CoreUserSchema.model_validate(admin))


async def _seed_paused_run(*, workflow_created_id: int, run_created_id: int) -> tuple[int, str]:
    suffix = uuid.uuid4().hex
    run_id = f"workflow-{suffix}"
    async with async_db_session() as db, db.begin():
        workflow = AiWorkflowModel(
            name="归属校验测试",
            code=f"resume-scope-{suffix}",
            steps=[{"team_code": "demo"}],
            status=0,
            created_id=workflow_created_id,
        )
        db.add(workflow)
        await db.flush()
        db.add(
            AiWorkflowRunModel(
                workflow_id=workflow.id,
                workflow_code=workflow.code,
                workflow_name=workflow.name,
                agno_run_id=run_id,
                requirements=[{"step_id": "step-1"}],
                session_id="session-1",
                status="paused",
                created_id=run_created_id,
            )
        )
        workflow_id = workflow.id
    return workflow_id, run_id


async def test_resume_rejects_paused_run_of_another_user(test_client, monkeypatch) -> None:
    owner = await _admin_auth()
    other_id = 987654321
    workflow_id, run_id = await _seed_paused_run(workflow_created_id=other_id, run_created_id=owner.user.id)

    async def fail_build(*args, **kwargs):
        raise AssertionError("不应进入恢复执行")

    monkeypatch.setattr(AiWorkflowService, "_build_engine", fail_build)
    other = AuthSchema(user=CoreUserSchema(id=other_id, username="other-user"))
    async with async_db_session() as db:
        with pytest.raises(ValueError, match="不存在或已处理"):
            await AiWorkflowService(other, db).resume(workflow_id, run_id, "session-1", "step-1", True, None)


async def test_resume_rejects_mismatched_session_or_step(test_client, monkeypatch) -> None:
    owner = await _admin_auth()
    workflow_id, run_id = await _seed_paused_run(
        workflow_created_id=owner.user.id,
        run_created_id=owner.user.id,
    )

    async def fail_build(*args, **kwargs):
        raise AssertionError("不应进入恢复执行")

    monkeypatch.setattr(AiWorkflowService, "_build_engine", fail_build)
    async with async_db_session() as db:
        service = AiWorkflowService(owner, db)
        with pytest.raises(ValueError, match="会话不匹配"):
            await service.resume(workflow_id, run_id, "other-session", "step-1", True, None)
        with pytest.raises(ValueError, match="步骤不匹配"):
            await service.resume(workflow_id, run_id, "session-1", "other-step", True, None)


async def test_resume_marks_old_paused_row_resumed(test_client, monkeypatch) -> None:
    """恢复成功且再次暂停后，只应留下新的一条 paused 记录。"""
    owner = await _admin_auth()
    workflow_id, run_id = await _seed_paused_run(
        workflow_created_id=owner.user.id,
        run_created_id=owner.user.id,
    )

    class _Engine:
        async def acontinue_run(self, **kwargs):
            return SimpleNamespace(
                is_paused=True,
                run_id=run_id,
                step_requirements=[
                    SimpleNamespace(
                        step_id="step-2",
                        step_name="第二步",
                        confirmation_message="继续确认",
                        requires_confirmation=True,
                        requires_user_input=False,
                        requires_output_review=False,
                    )
                ],
            )

    async def fake_build_engine(self, *args, **kwargs):
        return _Engine(), [], {"last_success": "ok"}

    monkeypatch.setattr(AiWorkflowService, "_build_engine", fake_build_engine)
    async with async_db_session() as db:
        result = await AiWorkflowService(owner, db).resume(
            workflow_id, run_id, "session-1", "step-1", True, None
        )
        assert result["status"] == "paused"
        await db.commit()

    async with async_db_session() as db:
        rows = (
            await db.execute(
                select(AiWorkflowRunModel)
                .where(AiWorkflowRunModel.agno_run_id == run_id)
                .order_by(AiWorkflowRunModel.id)
            )
        ).scalars().all()
    assert [row.status for row in rows] == ["resumed", "paused"]
    assert rows[1].requirements[0]["step_id"] == "step-2"
