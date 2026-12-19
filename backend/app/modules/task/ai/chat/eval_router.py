"""AI 评测与回答反馈路由。"""

from typing import Annotated

from fastapi import APIRouter, Body, Depends, Query, Security
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.common.response import ResponseSchema, SuccessResponse
from app.core.base_schema import AuthSchema
from app.core.concurrency import AI_CHAT_CONCURRENCY
from app.core.dependencies import AuthPermission, redis_getter
from app.core.exceptions import CustomException
from app.core.router_class import OperationLogRoute

from .schema import (
    AiAnswerEvalSchema,
    AiChatFeedbackEvalSchema,
    AiChatFeedbackSchema,
    AiEvalCaseSetDeleteSchema,
    AiEvalCaseSetSchema,
    AiEvalDeleteSchema,
    AiEvalSuiteSchema,
    AiRetrievalEvalSchema,
)

router = APIRouter(route_class=OperationLogRoute)


@router.post(
    "/knowledge/eval/cases/save",
    summary="保存评测用例集",
    response_model=ResponseSchema[dict],
)
async def save_case_set_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    data: Annotated[AiEvalCaseSetSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import save_case_set

    record_id = await save_case_set(auth, data.name, [item.model_dump() for item in data.cases])
    return SuccessResponse(data={"id": record_id}, msg="评测用例集已保存")


@router.get(
    "/knowledge/eval/cases/list",
    summary="查询评测用例集",
    response_model=ResponseSchema[list[dict]],
)
async def list_case_sets_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import list_case_sets

    return SuccessResponse(data=await list_case_sets(auth), msg="查询评测用例集成功")


@router.delete(
    "/knowledge/eval/cases/delete",
    summary="删除评测用例集",
    response_model=ResponseSchema[dict],
)
async def delete_case_set_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    data: Annotated[AiEvalCaseSetDeleteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import delete_case_set

    return SuccessResponse(
        data={"deleted": await delete_case_set(auth, data.record_id)},
        msg="评测用例集已删除",
    )


@router.get(
    "/knowledge/eval/list",
    summary="查询当前用户的评测记录",
    response_model=ResponseSchema[list[dict]],
)
async def eval_list_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import list_eval_records

    return SuccessResponse(data=await list_eval_records(auth), msg="查询评测记录成功")


@router.delete(
    "/knowledge/eval/delete",
    summary="删除评测记录",
    response_model=ResponseSchema[dict],
)
async def eval_delete_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:delete"]))],
    data: Annotated[AiEvalDeleteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import delete_eval_record

    return SuccessResponse(data={"deleted": await delete_eval_record(auth, data.record_id)}, msg="评测记录已删除")


@router.post(
    "/knowledge/retrieval/eval",
    summary="评测知识库检索命中率（hit@k / MRR）",
    response_model=ResponseSchema[dict],
)
async def evaluate_retrieval_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    data: Annotated[AiRetrievalEvalSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.knowledge.service import evaluate_retrieval

    try:
        cases = [item.model_dump() for item in data.cases]
        result = await evaluate_retrieval(auth, cases, data.top_k)
        from app.modules.task.ai.chat.evaluation import save_eval_record

        result["eval_id"] = await save_eval_record(auth, "retrieval", "检索评测", cases, result)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="检索评测完成")


@router.post(
    "/knowledge/answer/eval",
    summary="评测知识库回答质量",
    response_model=ResponseSchema[dict],
)
async def evaluate_answer_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiAnswerEvalSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import evaluate_answer

    try:
        result = await evaluate_answer(
            auth,
            redis,
            data.query,
            data.answer,
            data.expected_answer,
            data.criteria,
        )
        from app.modules.task.ai.chat.evaluation import save_eval_record

        result["eval_id"] = await save_eval_record(
            auth,
            "answer",
            "回答评测",
            {
                "query": data.query,
                "answer": data.answer,
                "expected_answer": data.expected_answer,
            },
            result,
        )
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="回答评测完成")


@router.post(
    "/knowledge/eval/suite/run",
    summary="使用 Agno Eval Suite 运行 Agent 评测",
    response_model=ResponseSchema[dict],
)
async def run_eval_suite_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiEvalSuiteSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.evaluation import run_native_suite

    try:
        result = await run_native_suite(
            auth,
            redis,
            data.name,
            [item.model_dump() for item in data.cases],
            data.team_code,
            data.min_pass_rate,
        )
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="Agent 评测完成")


@router.post(
    "/feedback",
    summary="提交 AI 回答反馈（👍/👎）",
    response_model=ResponseSchema[dict],
)
async def save_feedback_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    data: Annotated[AiChatFeedbackSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.feedback_service import save_feedback

    result = await save_feedback(
        auth,
        session_id=data.session_id,
        message_id=data.message_id,
        question=data.question,
        answer=data.answer,
        rating=data.rating,
        comment=data.comment,
    )
    return SuccessResponse(data=result, msg="反馈已记录")


@router.get(
    "/feedback/list",
    summary="查询 AI 回答反馈",
    response_model=ResponseSchema[list[dict]],
)
async def list_feedback_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    session_id: Annotated[str | None, Query(max_length=64, description="会话ID")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> JSONResponse:
    from app.modules.task.ai.chat.feedback_service import list_feedback

    result = await list_feedback(auth, session_id=session_id, limit=limit)
    return SuccessResponse(data=result, msg="查询回答反馈成功")


@router.post(
    "/feedback/eval",
    summary="用回答反馈运行 Agno Eval Suite",
    response_model=ResponseSchema[dict],
)
async def run_feedback_eval_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
    _concurrency: AI_CHAT_CONCURRENCY,
    redis: Annotated[Redis, Depends(redis_getter)],
    data: Annotated[AiChatFeedbackEvalSchema, Body()],
) -> JSONResponse:
    from app.modules.task.ai.chat.feedback_service import run_feedback_eval

    try:
        result = await run_feedback_eval(auth, redis, data.feedback_ids, data.min_pass_rate)
    except RuntimeError as exc:
        raise CustomException(msg=str(exc)) from exc
    return SuccessResponse(data=result, msg="反馈评测完成")


@router.get(
    "/knowledge/eval/golden",
    summary="查询内置 AI 评测基线用例",
    response_model=ResponseSchema[dict],
)
async def golden_cases_controller(
    auth: Annotated[AuthSchema, Security(AuthPermission(["module_task:ai:chat:query", "module_task:ai:run:query"]))],
) -> JSONResponse:
    from app.modules.task.ai.chat.eval_gate import DEFAULT_GATE_NAME, load_golden_cases

    cases = load_golden_cases()
    return SuccessResponse(
        data={"name": DEFAULT_GATE_NAME, "count": len(cases), "cases": cases},
        msg="查询评测基线成功",
    )
