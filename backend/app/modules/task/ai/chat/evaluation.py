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


async def run_native_suite(
    auth: Any,
    redis: Any,
    name: str,
    cases: list[dict[str, Any]],
    team_code: str = "",
    min_pass_rate: float = 0.8,
) -> dict[str, Any]:
    """用 Agno Eval Suite 原生运行一组 Agent/Team 用例。"""
    from agno.eval.suite import Case, arun_cases

    model_config = await get_user_model_config(redis, auth.user.id) if redis is not None else None
    factory = AgnoFactory()
    judge_model = factory.build_model(model_config)
    session_id = f"eval-suite-{__import__('uuid').uuid4().hex}"
    toolkits: list[Any] = []
    team = None
    db_ctx = None
    if team_code:
        from app.core.database import async_db_session
        from app.modules.task.ai.management.service import AiTeamService

        db_ctx = async_db_session()
        db = await db_ctx.__aenter__()
        try:
            team, toolkits, _, _ = await AiTeamService(auth, db).build_by_code(
                team_code, session_id, redis
            )
            return await _run_suite_cases(
                auth, name, cases, team, judge_model, arun_cases, Case, toolkits, min_pass_rate
            )
        finally:
            for toolkit in toolkits:
                try:
                    await toolkit.close()
                except Exception:
                    pass
            await db_ctx.__aexit__(None, None, None)

    team = factory.create_agent(
        user_id=str(auth.user.id),
        team_id=f"eval-{auth.user.id}",
        session_id=session_id,
        tools=[],
    )
    return await _run_suite_cases(
        auth, name, cases, team, judge_model, arun_cases, Case, toolkits, min_pass_rate
    )


async def _run_suite_cases(
    auth: Any,
    name: str,
    cases: list[dict[str, Any]],
    team: Any,
    judge_model: Any,
    arun_cases: Any,
    case_cls: Any,
    toolkits: list[Any],
    min_pass_rate: float = 0.8,
) -> dict[str, Any]:
    native_cases = [
        case_cls(
            name=f"case-{index + 1}",
            input=str(item.get("input") or ""),
            team=team,
            criteria=str(item.get("criteria") or "").strip() or None,
            expected_tool_calls=tuple(item.get("expected_tool_calls") or []),
            allow_additional_tool_calls=True,
            judge_model=judge_model,
        )
        for index, item in enumerate(cases)
    ]
    result = await arun_cases(
        native_cases,
        name=name,
        judge_model=judge_model,
        default_timeout=120,
    )
    payload = result.to_dict()
    total = int(payload.get("total") or 0)
    passed = int(payload.get("passed") or 0)
    pass_rate = passed / total if total else 0.0
    payload["pass_rate"] = round(pass_rate, 4)
    payload["gate_passed"] = pass_rate >= min_pass_rate
    payload["min_pass_rate"] = min_pass_rate
    eval_id = await save_eval_record(auth, "suite", name, cases, payload)
    return {**payload, "eval_id": eval_id}
