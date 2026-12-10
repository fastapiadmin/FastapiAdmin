"""AI 回答质量评测：使用 Agno AgentAsJudgeEval。"""

from __future__ import annotations

from typing import Any

from agno.eval.agent_as_judge import AgentAsJudgeEval

from app.modules.task.ai.chat.crud import _get_agno_db
from app.modules.task.ai.chat.service import get_user_model_config
from app.utils.ai_factory import AgnoFactory


async def evaluate_answer(
    auth: Any,
    redis: Any,
    query: str,
    answer: str,
    expected_answer: str = "",
    criteria: str = "",
) -> dict[str, Any]:
    """按标准对已有回答打分，不重新生成回答。"""
    guidelines = criteria.strip() or (
        "从准确性、完整性、是否基于给定知识、是否存在编造四个维度评估回答。"
        "如果提供了参考答案，必须与参考答案的关键事实一致。"
    )
    if expected_answer.strip():
        guidelines += f"\n参考答案：{expected_answer.strip()}"
    model_config = await get_user_model_config(redis, auth.user.id) if redis is not None else None
    evaluator = AgentAsJudgeEval(
        name="knowledge_answer_quality",
        criteria=guidelines,
        scoring_strategy="numeric",
        threshold=7,
        model=AgnoFactory().build_model(model_config),
        db=_get_agno_db(),
        telemetry=False,
        print_summary=False,
        print_results=False,
    )
    result = await evaluator.arun(input=query, output=answer)
    if result is None or not result.results:
        raise RuntimeError("评测未返回结果")
    first = result.results[0]
    return {
        "score": first.score,
        "passed": first.passed,
        "reason": first.reason,
        "criteria": guidelines,
        "pass_rate": result.pass_rate,
    }


async def save_eval_record(
    auth: Any,
    eval_type: str,
    name: str,
    cases: Any,
    result: Any,
) -> int:
    """保存一次评测快照，返回记录 ID。"""
    from app.core.database import async_db_session

    from .eval_model import AiEvalRecordModel

    async with async_db_session() as db:
        record = AiEvalRecordModel(
            name=name[:200],
            eval_type=eval_type,
            cases=cases,
            result=result,
            user_id=auth.user.id,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return int(record.id)


async def list_eval_records(auth: Any, limit: int = 20) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from app.core.database import async_db_session

    from .eval_model import AiEvalRecordModel

    async with async_db_session() as db:
        rows = (
            await db.execute(
                select(AiEvalRecordModel)
                .where(
                    AiEvalRecordModel.user_id == auth.user.id,
                    AiEvalRecordModel.is_deleted.is_(False),
                )
                .order_by(AiEvalRecordModel.created_time.desc())
                .limit(max(1, min(limit, 100)))
            )
        ).scalars().all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "eval_type": row.eval_type,
            "cases": row.cases,
            "result": row.result,
            "created_time": row.created_time.isoformat() if row.created_time else None,
        }
        for row in rows
    ]


async def delete_eval_record(auth: Any, record_id: int) -> bool:
    from sqlalchemy import update

    from app.core.database import async_db_session

    from .eval_model import AiEvalRecordModel

    async with async_db_session() as db:
        result = await db.execute(
            update(AiEvalRecordModel)
            .where(AiEvalRecordModel.id == record_id, AiEvalRecordModel.user_id == auth.user.id)
            .values(is_deleted=True)
        )
        await db.commit()
        return bool(result.rowcount)


async def save_case_set(auth: Any, name: str, cases: Any) -> int:
    from app.core.database import async_db_session

    from .eval_case_model import AiEvalCaseSetModel

    async with async_db_session() as db:
        record = AiEvalCaseSetModel(name=name[:200], cases=cases, user_id=auth.user.id)
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return int(record.id)


async def list_case_sets(auth: Any, limit: int = 20) -> list[dict[str, Any]]:
    from sqlalchemy import select

    from app.core.database import async_db_session

    from .eval_case_model import AiEvalCaseSetModel

    async with async_db_session() as db:
        rows = (
            await db.execute(
                select(AiEvalCaseSetModel)
                .where(
                    AiEvalCaseSetModel.user_id == auth.user.id,
                    AiEvalCaseSetModel.is_deleted.is_(False),
                )
                .order_by(AiEvalCaseSetModel.created_time.desc())
                .limit(max(1, min(limit, 100)))
            )
        ).scalars().all()
    return [
        {
            "id": row.id,
            "name": row.name,
            "cases": row.cases,
            "created_time": row.created_time.isoformat() if row.created_time else None,
        }
        for row in rows
    ]


async def delete_case_set(auth: Any, record_id: int) -> bool:
    from sqlalchemy import update

    from app.core.database import async_db_session

    from .eval_case_model import AiEvalCaseSetModel

    async with async_db_session() as db:
        result = await db.execute(
            update(AiEvalCaseSetModel)
            .where(AiEvalCaseSetModel.id == record_id, AiEvalCaseSetModel.user_id == auth.user.id)
            .values(is_deleted=True, deleted_time=__import__("datetime").datetime.now(__import__("datetime").UTC))
        )
        await db.commit()
        return bool(result.rowcount)
