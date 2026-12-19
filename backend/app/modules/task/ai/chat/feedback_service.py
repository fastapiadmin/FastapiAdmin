"""AI 回答反馈：收集 👍/👎，并把踩过的答案回流为 Agno Eval Suite 用例。

流程：聊天页每条助手回答可评价 up/down（down 可附补充说明）→ 落库 ai_chat_feedback →
评测入口把反馈转成 Case(input=问题, criteria=补充说明+通用质量要求) 交给
``evaluation.run_native_suite`` 用 Agno 原生 Eval Suite 重跑并留档。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, update

from app.core.exceptions import CustomException

from .feedback_model import AiChatFeedbackModel

FEEDBACK_RATINGS = ("up", "down")
DEFAULT_FEEDBACK_CRITERIA = "回答应准确回应用户的问题，给出明确的结论、依据与可执行的下一步；不要编造无法确认的信息。"


def feedback_to_case(question: str, comment: str = "") -> dict[str, str]:
    """把一条反馈转成 Agno Eval Suite 的 Case 参数（input + criteria）。"""
    criteria = DEFAULT_FEEDBACK_CRITERIA
    note = (comment or "").strip()
    if note:
        criteria = f"用户对上一次回答的补充说明：{note}\n{criteria}"
    return {"input": question, "criteria": criteria}


def _feedback_out(row: AiChatFeedbackModel) -> dict[str, Any]:
    return {
        "id": int(row.id),
        "session_id": row.session_id,
        "message_id": row.message_id,
        "question": row.question,
        "answer": row.answer,
        "rating": row.rating,
        "comment": row.comment or "",
        "eval_record_id": row.eval_record_id,
        "created_time": row.created_time.isoformat() if row.created_time else None,
        "updated_time": row.updated_time.isoformat() if row.updated_time else None,
    }


async def save_feedback(
    auth: Any,
    *,
    session_id: str,
    message_id: str,
    question: str,
    answer: str,
    rating: str,
    comment: str = "",
) -> dict[str, Any]:
    """保存/更新当前用户对某条 AI 回答的反馈（同一消息重复评价覆盖旧值）。"""
    from app.core.database import async_db_session

    from .crud import ChatSessionCRUD

    if rating not in FEEDBACK_RATINGS:
        raise CustomException(msg="评价只能是 up 或 down")
    session = await ChatSessionCRUD(auth).get_by_id(session_id)
    if session is None:
        raise CustomException(msg="会话不存在或无权访问")

    user_id = int(getattr(auth.user, "id"))
    async with async_db_session() as db:
        stmt = (
            select(AiChatFeedbackModel)
            .where(
                AiChatFeedbackModel.user_id == user_id,
                AiChatFeedbackModel.session_id == session_id,
                AiChatFeedbackModel.message_id == message_id,
                AiChatFeedbackModel.is_deleted.is_(False),
            )
            .limit(1)
        )
        row = (await db.execute(stmt)).scalar_one_or_none()
        if row is None:
            row = AiChatFeedbackModel(
                user_id=user_id,
                session_id=session_id,
                message_id=message_id,
                question=question.strip(),
                answer=answer,
                rating=rating,
                comment=(comment or "").strip(),
            )
            db.add(row)
        else:
            row.question = question.strip()
            row.answer = answer
            row.rating = rating
            row.comment = (comment or "").strip()
        await db.commit()
        await db.refresh(row)
        return _feedback_out(row)


async def list_feedback(auth: Any, session_id: str | None = None, limit: int = 50) -> list[dict[str, Any]]:
    """列出当前用户的反馈（最新在前）。只返回自己的数据，可按会话过滤。"""
    from app.core.database import async_db_session

    size = max(1, min(int(limit or 50), 200))
    stmt = select(AiChatFeedbackModel).where(
        AiChatFeedbackModel.user_id == int(getattr(auth.user, "id")),
        AiChatFeedbackModel.is_deleted.is_(False),
    )
    if session_id:
        stmt = stmt.where(AiChatFeedbackModel.session_id == session_id)
    stmt = stmt.order_by(AiChatFeedbackModel.created_time.desc(), AiChatFeedbackModel.id.desc()).limit(size)
    async with async_db_session() as db:
        rows = (await db.execute(stmt)).scalars().all()
    return [_feedback_out(row) for row in rows]


async def run_feedback_eval(auth: Any, redis: Any, feedback_ids: list[int], min_pass_rate: float = 0.8) -> dict[str, Any]:
    """把选中的反馈转成 Agno Eval Suite 用例跑一遍，并把评测记录 ID 回填到反馈。"""
    from app.core.database import async_db_session
    from app.modules.task.ai.chat.evaluation import run_native_suite

    ids = list(dict.fromkeys(int(i) for i in feedback_ids))
    if not ids:
        raise CustomException(msg="请选择要评测的反馈")
    async with async_db_session() as db:
        rows = (
            (
                await db.execute(
                    select(AiChatFeedbackModel)
                    .where(
                        AiChatFeedbackModel.id.in_(ids),
                        AiChatFeedbackModel.user_id == int(getattr(auth.user, "id")),
                        AiChatFeedbackModel.is_deleted.is_(False),
                    )
                    .order_by(AiChatFeedbackModel.created_time.asc(), AiChatFeedbackModel.id.asc())
                )
            )
            .scalars()
            .all()
        )
    if not rows:
        raise CustomException(msg="反馈不存在或无权访问")

    cases = [feedback_to_case(row.question, row.comment or "") for row in rows]
    result = await run_native_suite(auth, redis, "用户反馈评测", cases, "", min_pass_rate)
    eval_id = result.get("eval_id")
    if eval_id:
        async with async_db_session() as db:
            await db.execute(update(AiChatFeedbackModel).where(AiChatFeedbackModel.id.in_([row.id for row in rows])).values(eval_record_id=int(eval_id)))
            await db.commit()
    result["feedback_ids"] = [int(row.id) for row in rows]
    return result
