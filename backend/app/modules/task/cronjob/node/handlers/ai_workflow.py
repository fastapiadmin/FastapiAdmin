"""流程编排中的 Agno Workflow 节点。

当前注册的是可运行的 AI 运维值班摘要 Workflow；后续新增 Workflow
时通过 workflow_code 扩展，不在这里直接执行任意 Python。
"""

from __future__ import annotations

from typing import Any

from app.core.logger import logger

from .base import HandlerParam, HandlerSpec

SUPPORTED_WORKFLOWS = {"ops_digest"}


async def run(workflow_code: str = "ops_digest") -> dict[str, Any]:
    """用当前编排运行人的权限执行一个已注册的 AI Workflow。"""
    code = str(workflow_code or "ops_digest").strip()
    if code not in SUPPORTED_WORKFLOWS:
        raise ValueError(f"不支持的 AI Workflow: {code}")
    from app.core.database import async_db_session
    from app.modules.task.ai.management.context import get_execution_auth
    from app.modules.task.ai.management.service import AiWorkflowService
    from app.modules.task.ai.management.worker import get_main_redis
    from app.modules.task.ai.ops.workflow import run_ops_digest

    auth = get_execution_auth()
    if auth is None:
        raise RuntimeError("AI Workflow 节点缺少当前用户上下文，只能从流程编排运行")
    if code == "ops_digest":
        result = await run_ops_digest(auth, get_main_redis())
    else:
        async with async_db_session() as db:
            result = await AiWorkflowService(auth, db).run_by_code(code, "执行 AI Workflow", None, get_main_redis())
    logger.info(
        "流程编排 AI Workflow 完成: workflow={} user={}",
        code,
        auth.user.username,
    )
    return {"workflow_code": code, **result}


HANDLER_SPECS = (
    HandlerSpec(
        key="ai.workflow.run",
        label="AI Workflow",
        description="执行已注册的 Agno Workflow；当前支持 AI 运维值班摘要，使用当前编排运行人的权限。",
        params=(
            HandlerParam(
                "workflow_code",
                "Workflow 编码",
                "string",
                True,
                "ops_digest",
                "当前支持：ops_digest（AI 运维值班摘要）",
            ),
        ),
    ),
)
