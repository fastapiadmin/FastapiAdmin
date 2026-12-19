"""AI 运维值班的原生 HITL 跟进流程。

Agno Workflow 在创建跟进工单这一步暂停；只有用户确认后才继续执行。
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from agno.workflow import Workflow
from agno.workflow.step import Step
from agno.workflow.types import HumanReview, StepInput, StepOutput, StepRequirement

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.core.logger import logger
from app.modules.system.ticket.schema import TicketCreateSchema
from app.modules.system.ticket.service import TicketService
from app.modules.task.ai.chat.crud import TEAM_ID, _get_agno_db
from app.modules.task.ai.chat.service import get_user_model_config
from app.modules.task.ai.ops.workflow import collect_metrics, parse_digest_content
from app.modules.task.ai.tools.registry import build_readonly_tools
from app.utils.ai_factory import AgnoFactory

_CONFIRM_PREFIX = "ai:ops:followup:"
_CONFIRM_TTL = 900


def _workflow(
    auth: AuthSchema, redis: Any, session_id: str, model_config: dict[str, Any] | None
) -> Workflow:
    team = AgnoFactory().create_agent(
        user_id=auth.user.username or "user",
        team_id=TEAM_ID,
        session_id=session_id,
        model_config=model_config,
        tools=build_readonly_tools(auth, redis),
    )

    async def collect_step(_: StepInput) -> StepOutput:
        return StepOutput(content=await collect_metrics(auth, redis))

    async def analyze_step(step_input: StepInput) -> StepOutput:
        metrics = step_input.previous_step_content or {}
        prompt = (
            "你是运维值班助手。基于以下指标输出 JSON："
            '{"summary":"结论","anomalies":["异常"],"actions":["建议"],"risk":"low|medium|high"}。'
            "不要输出 Markdown。指标："
            f"{json.dumps(metrics, ensure_ascii=False, default=str)}"
        )
        result = await team.arun(input=prompt)
        return StepOutput(content=getattr(result, "content", None) or result)

    async def create_followup(step_input: StepInput) -> StepOutput:
        digest = parse_digest_content(step_input.previous_step_content)
        summary = digest["summary"][:150] or "AI 运维值班发现异常"
        content = "\n".join(
            [
                "来源：AI 运维值班",
                f"摘要：{digest['summary']}",
                "异常：",
                *[f"- {item}" for item in digest["anomalies"]],
                "建议：",
                *[f"- {item}" for item in digest["actions"]],
            ]
        )
        async with async_db_session() as db, db.begin():
            ticket = await TicketService(auth, db).create(
                TicketCreateSchema(
                    title=f"【AI值班跟进】{summary}",
                    ticket_type="optimize",
                    summary=summary,
                    ticket_content=content,
                )
            )
        return StepOutput(content={"ticket_id": ticket.id, "title": ticket.title})

    return Workflow(
        id="ai_ops_followup",
        name="AI 运维值班跟进",
        description="分析异常后，经用户确认创建跟进工单",
        steps=[
            Step(name="collect", executor=collect_step),
            Step(name="analyze", executor=analyze_step),
            Step(
                name="create_followup",
                description="创建跟进工单",
                executor=create_followup,
                human_review=HumanReview(
                    requires_confirmation=True,
                    confirmation_message="是否根据本次运维摘要创建跟进工单？",
                ),
            ),
        ],
        session_id=session_id,
        user_id=auth.user.username or "user",
        db=_get_agno_db(),
        stream=False,
    )


async def start_followup(auth: AuthSchema, redis: Any) -> dict[str, Any]:
    """启动流程并在创建工单前暂停，返回 Agno 的暂停状态。"""
    session_id = f"ops-followup-{uuid.uuid4().hex}"
    model_config = await get_user_model_config(redis, auth.user.id) if redis is not None else None
    workflow = _workflow(auth, redis, session_id, model_config)
    result = await workflow.arun(input={"requested_by": auth.user.username or "user"})
    digest = None
    for step in result.step_results or []:
        if step.step_name == "analyze":
            digest = parse_digest_content(step.content)
            break
    digest = digest or {"summary": "未生成分析", "anomalies": [], "actions": [], "risk": "unknown"}
    requirement = (result.step_requirements or [None])[0]
    if not result.is_paused or requirement is None:
        raise ValueError("流程未进入确认状态")
    payload = {
        "user_id": str(auth.user.id),
        "session_id": session_id,
        "run_id": result.run_id,
        "step_id": requirement.step_id,
        "digest": digest,
    }
    # 桥接系统工单：暂停时生成一张「AI 待确认」工单，确认 / 拒绝后回写状态。
    async with async_db_session() as db, db.begin():
        from app.modules.task.ai.chat.hitl_ticket import create_hitl_ticket

        ticket_id = await create_hitl_ticket(
            auth,
            db,
            kind="followup",
            run_id=result.run_id,
            title="【AI 待确认】创建运维跟进工单",
            summary="AI 运维值班待确认：创建跟进工单",
            content="\n".join(
                [
                    "来源：AI 运维值班（Agno HumanReview）",
                    f"摘要：{digest.get('summary') or '-'}",
                    f"风险：{digest.get('risk') or 'unknown'}",
                    f"会话：{session_id}",
                    f"运行：{result.run_id}",
                    "处理方式：在这张工单里点「确认执行 / 拒绝」，或在 AI 助手「待确认操作」中确认。",
                ]
            ),
        )
        if ticket_id:
            payload["ticket_id"] = ticket_id
    await redis.set(
        f"{_CONFIRM_PREFIX}{result.run_id}",
        json.dumps(payload, ensure_ascii=False),
        ex=_CONFIRM_TTL,
    )
    return {
        "run_id": result.run_id,
        "session_id": session_id,
        "confirmation_message": requirement.confirmation_message,
        "digest": digest,
    }


async def list_pending_followups(auth: AuthSchema, redis: Any) -> list[dict[str, Any]]:
    """列出当前用户待确认的 HITL 跟进流程。"""
    if not hasattr(redis, "scan_iter"):
        return []
    user_id = str(auth.user.id) if auth.user else ""
    pending: list[dict[str, Any]] = []
    async for key in redis.scan_iter(match=f"{_CONFIRM_PREFIX}*", count=50):
        raw = await redis.get(key)
        if not raw:
            continue
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if str(payload.get("user_id")) != user_id:
            continue
        digest = payload.get("digest") or {}
        pending.append(
            {
                "run_id": payload.get("run_id") or str(key).rsplit(":", 1)[-1],
                "session_id": payload.get("session_id"),
                "summary": digest.get("summary") or "AI 运维值班待确认",
                "anomalies": digest.get("anomalies") or [],
                "actions": digest.get("actions") or [],
                "risk": digest.get("risk") or "unknown",
                "confirmation_message": "是否根据本次运维摘要创建跟进工单？",
            }
        )
    return pending


async def confirm_followup(auth: AuthSchema, redis: Any, run_id: str) -> dict[str, Any]:
    key = f"{_CONFIRM_PREFIX}{run_id}"
    raw = await redis.get(key)
    if not raw:
        raise ValueError("确认已过期，请重新发起")
    payload = json.loads(raw)
    if payload.get("user_id") != str(auth.user.id):
        raise PermissionError("确认不属于当前用户")
    model_config = await get_user_model_config(redis, auth.user.id) if redis is not None else None
    workflow = _workflow(auth, redis, payload["session_id"], model_config)
    result = await workflow.acontinue_run(
        run_id=run_id,
        session_id=payload["session_id"],
        step_requirements=[StepRequirement(step_id=payload["step_id"], confirmed=True)],
    )
    await redis.delete(key)
    if payload.get("ticket_id"):
        async with async_db_session() as db, db.begin():
            from app.modules.task.ai.chat.hitl_ticket import close_hitl_ticket

            await close_hitl_ticket(
                auth, db, payload.get("ticket_id"), approved=True, reply="已在 AI 助手确认并创建跟进工单"
            )
    logger.info("AI 运维跟进已确认: run_id={} user={}", run_id, auth.user.username)
    content = getattr(result, "content", None)
    return {"run_id": run_id, "status": "completed", "result": content}


async def reject_followup(auth: AuthSchema, redis: Any, run_id: str) -> dict[str, Any]:
    """拒绝 AI 运维跟进的待确认项（不创建跟进工单）。"""
    key = f"{_CONFIRM_PREFIX}{run_id}"
    raw = await redis.get(key)
    if not raw:
        raise ValueError("确认已过期，请重新发起")
    payload = json.loads(raw)
    if payload.get("user_id") != str(auth.user.id):
        raise PermissionError("确认不属于当前用户")
    await redis.delete(key)
    if payload.get("ticket_id"):
        async with async_db_session() as db, db.begin():
            from app.modules.task.ai.chat.hitl_ticket import close_hitl_ticket

            await close_hitl_ticket(
                auth, db, payload.get("ticket_id"), approved=False, reply="用户已拒绝创建跟进工单"
            )
    return {"run_id": run_id, "status": "rejected"}
