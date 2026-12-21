"""AI 运维值班 Workflow。

用 Agno Workflow 把「采集指标 → AI 分析 → 结构化输出」固定成可重试、
可观测的业务流程，而不是让模型在聊天里自由决定查什么。
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime
from typing import Any

from agno.workflow import Workflow
from agno.workflow.step import Step
from agno.workflow.types import StepInput, StepOutput

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.core.logger import logger
from app.modules.ai.chat.crud import TEAM_ID
from app.modules.ai.chat.service import get_user_model_config
from app.modules.ai.tools.registry import build_readonly_tools
from app.modules.monitor.online.service import OnlineService
from app.modules.system.ticket.schema import TicketQueryParam
from app.modules.system.ticket.service import TicketService
from app.modules.task.cronjob.job.schema import JobQueryParam
from app.modules.task.cronjob.job.service import JobService
from app.utils.ai_factory import AgnoFactory

_JSON_RE = re.compile(r"\{.*\}", re.S)


def parse_digest_content(content: Any) -> dict[str, Any]:
    """从模型输出中解析结构化摘要，失败时保留原文。"""
    text = str(content or "").strip()
    match = _JSON_RE.search(text)
    if match:
        try:
            data = json.loads(match.group(0))
            return {
                "summary": str(data.get("summary") or text),
                "anomalies": [str(x) for x in (data.get("anomalies") or [])],
                "actions": [str(x) for x in (data.get("actions") or [])],
                "risk": str(data.get("risk") or "unknown"),
            }
        except (TypeError, ValueError):
            pass
    return {"summary": text or "未生成摘要", "anomalies": [], "actions": [], "risk": "unknown"}


async def collect_metrics(auth: AuthSchema, redis: Any) -> dict[str, Any]:
    metrics: dict[str, Any] = {
        "generated_at": datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S"),
    }
    async with async_db_session() as db:
        scheduler = await JobService(auth, db).get_scheduler_status()
        metrics["scheduler"] = {
            "status": scheduler.status,
            "running": scheduler.is_running,
            "job_count": scheduler.job_count,
            "unschedulable_count": scheduler.unschedulable_count,
        }
        failed = await JobService(auth, db).get_job_log_page(
            1, 20, JobQueryParam(status=3)
        )
        pending = await TicketService(auth, db).page(1, 1, TicketQueryParam(status=0))
        online = await OnlineService.get_online_list(redis, db=db) if redis is not None else []
        metrics["failed_jobs_recent"] = failed.total
        metrics["failed_job_names"] = sorted(
            {str(item.job_name) for item in failed.items if item.job_name}
        )[:10]
        metrics["pending_tickets"] = pending.total
        metrics["online_sessions"] = len(online)
        metrics["online_users"] = len(
            {item.get("user_name") for item in online if item.get("user_name")}
        )
        metrics["redis_available"] = redis is not None
    return metrics


async def run_ops_digest(auth: AuthSchema, redis: Any) -> dict[str, Any]:
    """运行 Agno Workflow 并返回结构化运维摘要。"""
    model_config = await get_user_model_config(redis, auth.user.id) if redis is not None else None
    session_id = f"ops-digest-{uuid.uuid4().hex}"
    team = AgnoFactory().create_agent(
        user_id=auth.user.username or "user",
        team_id=TEAM_ID,
        session_id=session_id,
        model_config=model_config,
        tools=build_readonly_tools(auth, redis),
    )

    collected: dict[str, Any] = {}

    async def collect_step(_: StepInput) -> StepOutput:
        collected.update(await collect_metrics(auth, redis))
        return StepOutput(content=collected)

    async def analyze_step(step_input: StepInput) -> StepOutput:
        metrics = step_input.previous_step_content or {}
        prompt = (
            "你是 FastapiAdmin 的运维值班助手。请基于以下真实指标生成运维摘要：\n"
            f"{json.dumps(metrics, ensure_ascii=False, default=str)}\n\n"
            "只输出 JSON，格式严格为："
            '{"summary":"一句话总体结论","anomalies":["异常1"],"actions":["建议动作1"],"risk":"low|medium|high"}。'
            "不要输出 Markdown 代码块，不要编造指标中没有的数据。"
        )
        result = await team.arun(input=prompt)
        return StepOutput(content=getattr(result, "content", None) or result)

    async def finalize_step(step_input: StepInput) -> StepOutput:
        parsed = parse_digest_content(step_input.previous_step_content)
        return StepOutput(content=parsed)

    workflow = Workflow(
        id="ai_ops_digest",
        name="AI 运维值班",
        description="采集系统指标，分析异常并给出处置建议",
        steps=[
            Step(name="collect", description="采集调度器、任务、工单和在线用户指标", executor=collect_step),
            Step(name="analyze", description="分析指标并输出结构化建议", executor=analyze_step),
            Step(name="finalize", description="解析结构化输出", executor=finalize_step),
        ],
        session_id=session_id,
        user_id=auth.user.username or "user",
        stream=False,
    )
    result = await workflow.arun(input={"requested_by": auth.user.username or "user"})
    content = getattr(result, "content", None) or result
    parsed = parse_digest_content(content)
    # StepOutput 的 dict 会原样成为 content；若解析失败则保留原回答
    if isinstance(content, dict):
        parsed = content
    logger.info("AI 运维值班完成: user={} risk={}", auth.user.username, parsed.get("risk"))
    return {"session_id": session_id, **parsed, "metrics": collected}
