"""AI 智能体中心服务与 TeamRuntime。"""

from __future__ import annotations

import asyncio
import inspect
import time
import uuid
from typing import Any

from agno.compaction.compaction import Compaction
from agno.workflow import Workflow
from agno.workflow.condition import Condition
from agno.workflow.loop import Loop
from agno.workflow.parallel import Parallel
from agno.workflow.router import Router
from agno.workflow.step import Step
from agno.workflow.types import HumanReview, StepInput, StepOutput, StepRequirement
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.base_schema import AuthSchema
from app.core.column_permission import apply_column_mask, load_allowed_columns
from app.core.exceptions import CustomException
from app.modules.ai.mcp_policy import ensure_mcp_stdio_allowed
from app.utils.ai_factory import AgnoFactory
from app.utils.common_util import search_to_dict
from app.utils.ssrf_guard import validate_outbound_url_async

from .crud import AiAgentCRUD, AiMcpCRUD, AiSkillCRUD, AiTeamCRUD, AiWorkflowCRUD, AiWorkflowRunCRUD
from .model import AiAgentModel, AiMcpServerModel, AiSkillModel, AiTeamModel, AiWorkflowModel, AiWorkflowRunModel
from .schema import (
    AiAgentCreateSchema,
    AiAgentOutSchema,
    AiAgentQueryParam,
    AiAgentUpdateSchema,
    AiMcpCreateSchema,
    AiMcpOutSchema,
    AiMcpQueryParam,
    AiMcpUpdateSchema,
    AiSkillCreateSchema,
    AiSkillOutSchema,
    AiSkillQueryParam,
    AiSkillUpdateSchema,
    AiTeamCreateSchema,
    AiTeamOutSchema,
    AiTeamQueryParam,
    AiTeamUpdateSchema,
    AiWorkflowCreateSchema,
    AiWorkflowOutSchema,
    AiWorkflowQueryParam,
    AiWorkflowRunOutSchema,
    AiWorkflowRunQueryParam,
    AiWorkflowUpdateSchema,
)


class _BaseService:
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def _page(self, crud: Any, out_schema: Any, page_no: int, page_size: int, search: Any, order_by: Any):
        return await crud.page(
            offset=(page_no - 1) * page_size,
            limit=page_size,
            order_by=order_by or [{"id": "asc"}],
            search=search_to_dict(search),
            out_schema=out_schema,
        )

    async def _mask_page(self, result: Any, path: str, fields: dict[str, tuple[str, ...]]) -> Any:
        if not hasattr(result, "items"):
            return result
        allowed = await load_allowed_columns(self.db, getattr(self.auth, "user", None), path)
        for item in result.items:
            apply_column_mask(item, allowed, fields)
        return result

    async def _mask_detail(self, result: Any, path: str, fields: dict[str, tuple[str, ...]]) -> Any:
        allowed = await load_allowed_columns(self.db, getattr(self.auth, "user", None), path)
        apply_column_mask(result, allowed, fields)
        return result

    async def _delete(self, crud: Any, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="请选择要删除的数据")
        await crud.delete(ids=ids)


_AI_AGENT_COLUMNS = {"name": ("name",), "code": ("code",), "dept_id": ("dept_id",), "status": ("status",), "created_time": ("created_time",)}
_AI_TEAM_COLUMNS = {"name": ("name",), "code": ("code",), "dept_id": ("dept_id",), "status": ("status",), "created_time": ("created_time",)}
_AI_SKILL_COLUMNS = {"name": ("name",), "code": ("code",), "status": ("status",), "created_time": ("created_time",)}
_AI_MCP_COLUMNS = {"name": ("name",), "code": ("code",), "status": ("status",), "created_time": ("created_time",)}
_AI_WORKFLOW_COLUMNS = {"name": ("name",), "code": ("code",), "status": ("status",), "created_time": ("created_time",)}


class AiAgentService(_BaseService):
    async def page(self, page_no: int, page_size: int, search: AiAgentQueryParam | None = None, order_by=None):
        result = await self._page(AiAgentCRUD(self.auth, self.db), AiAgentOutSchema, page_no, page_size, search, order_by)
        return await self._mask_page(result, "/ai/agent", _AI_AGENT_COLUMNS)

    async def detail(self, id: int) -> AiAgentOutSchema:
        obj = await AiAgentCRUD(self.auth, self.db).get_or_404(id=id)
        return await self._mask_detail(AiAgentOutSchema.model_validate(obj), "/ai/agent", _AI_AGENT_COLUMNS)

    async def create(self, data: AiAgentCreateSchema) -> AiAgentOutSchema:
        obj = await AiAgentCRUD(self.auth, self.db).create(data=data)
        return AiAgentOutSchema.model_validate(obj)

    async def update(self, id: int, data: AiAgentUpdateSchema) -> AiAgentOutSchema:
        obj = await AiAgentCRUD(self.auth, self.db).update(id=id, data=data)
        return AiAgentOutSchema.model_validate(obj)

    async def delete(self, ids: list[int]) -> None:
        await self._delete(AiAgentCRUD(self.auth, self.db), ids)


class AiTeamService(_BaseService):
    async def page(self, page_no: int, page_size: int, search: AiTeamQueryParam | None = None, order_by=None):
        result = await self._page(AiTeamCRUD(self.auth, self.db), AiTeamOutSchema, page_no, page_size, search, order_by)
        return await self._mask_page(result, "/ai/team", _AI_TEAM_COLUMNS)

    async def detail(self, id: int) -> AiTeamOutSchema:
        obj = await AiTeamCRUD(self.auth, self.db).get_or_404(id=id)
        return await self._mask_detail(AiTeamOutSchema.model_validate(obj), "/ai/team", _AI_TEAM_COLUMNS)

    async def create(self, data: AiTeamCreateSchema) -> AiTeamOutSchema:
        obj = await AiTeamCRUD(self.auth, self.db).create(data=data)
        return AiTeamOutSchema.model_validate(obj)

    async def update(self, id: int, data: AiTeamUpdateSchema) -> AiTeamOutSchema:
        obj = await AiTeamCRUD(self.auth, self.db).update(id=id, data=data)
        return AiTeamOutSchema.model_validate(obj)

    async def delete(self, ids: list[int]) -> None:
        await self._delete(AiTeamCRUD(self.auth, self.db), ids)

    async def run(self, id: int, message: str, session_id: str | None, redis: Any = None) -> dict[str, Any]:
        team_row = await AiTeamCRUD(self.auth, self.db).get_or_404(id=id)
        return await self._run_row(team_row, message, session_id, redis)

    async def run_by_code(
        self, code: str, message: str, session_id: str | None, redis: Any = None
    ) -> dict[str, Any]:
        """按编码运行，供流程编排节点使用；权限由运行时 auth 上下文决定。"""
        team_row = (
            await self.db.execute(
                select(AiTeamModel).where(
                    AiTeamModel.code == code,
                    AiTeamModel.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if team_row is None:
            raise CustomException(msg=f"智能团队不存在: {code}")
        return await self._run_row(team_row, message, session_id, redis)

    async def _build_team(
        self, team_row: AiTeamModel, session_id: str | None, redis: Any = None
    ) -> tuple[Any, list[Any], Any, str]:
        if team_row.status != 0:
            raise CustomException(msg="智能团队已停用")
        agent_rows = await self._load_agents(team_row)
        if not agent_rows:
            raise CustomException(msg="智能团队没有可用成员")
        skill_map = await self._load_skills(agent_rows)


        mcp_map = await self._load_mcp_servers(agent_rows)
        mcp_toolkits: list[Any] = []
        mcp_prefixes: set[str] = set()
        from app.modules.ai.tools.audit import audit_tool
        from app.modules.ai.tools.registry import build_readonly_tools

        available_tools = {item.name: item for item in build_readonly_tools(self.auth, redis)}
        sid = session_id or f"ai-team-{uuid.uuid4().hex}"
        factory = AgnoFactory()
        model_config = next((row.llm_config for row in agent_rows if row.llm_config), None)
        model = factory.build_model(model_config)
        members = []
        from agno.agent import Agent
        from agno.skills import Skills

        from .skill_loader import DbSkillLoader

        for row in agent_rows:
            allowed = [available_tools[name] for name in (row.tool_keys or []) if name in available_tools]
            tools = [audit_tool(spec, self.auth, session_id=sid) for spec in allowed]
            if row.mcp_server_codes:
                from agno.tools.mcp import MCPTools

                for code in row.mcp_server_codes:
                    server = mcp_map.get(str(code))
                    if server is None or server.status != 0:
                        continue
                    included_tools = self._permitted_mcp_tools(server)
                    if included_tools == []:
                        continue
                    kwargs: dict[str, Any] = {
                        "transport": server.transport,
                        "include_tools": included_tools,
                        "timeout_seconds": server.timeout_seconds,
                    }
                    if server.transport == "stdio":
                        ensure_mcp_stdio_allowed(server.transport)
                        kwargs["command"] = server.command
                    else:
                        try:
                            await validate_outbound_url_async(server.url or "")
                        except ValueError as exc:
                            raise CustomException(msg=f"MCP 服务地址不安全: {exc}") from exc
                        kwargs["url"] = server.url
                    prefix = f"mcp_{server.code}"
                    mcp_prefixes.add(prefix)
                    toolkit = MCPTools(**kwargs, tool_name_prefix=prefix)
                    mcp_toolkits.append(toolkit)
                    tools.append(toolkit)
            agent_skills = [skill_map[code] for code in (row.skill_codes or []) if code in skill_map]
            skills_obj = Skills([DbSkillLoader(agent_skills)]) if agent_skills else None

            async def mcp_audit_hook(
                function_name: str,
                function_call: Any,
                arguments: dict[str, Any],
                _prefixes: set[str] = mcp_prefixes,
                _sid: str = sid,
            ) -> Any:
                if not any(function_name.startswith(prefix) for prefix in _prefixes):
                    result = function_call(**arguments)
                    return await result if inspect.isawaitable(result) else result
                started = time.perf_counter()
                try:
                    result = function_call(**arguments)
                    if inspect.isawaitable(result):
                        result = await result
                except Exception as exc:
                    from app.modules.ai.tools.audit import write_tool_audit

                    await write_tool_audit(
                        self.auth,
                        tool_name=function_name,
                        arguments=arguments,
                        result=None,
                        elapsed=time.perf_counter() - started,
                        error=f"{type(exc).__name__}: {exc}"[:300],
                        session_id=_sid,
                    )
                    raise
                from app.modules.ai.tools.audit import write_tool_audit

                await write_tool_audit(
                    self.auth,
                    tool_name=function_name,
                    arguments=arguments,
                    result=result,
                    elapsed=time.perf_counter() - started,
                    session_id=_sid,
                )
                return result

            members.append(
                Agent(
                    id=row.code,
                    name=row.name,
                    description=row.description or row.name,
                    instructions=row.instructions or None,
                    tools=tools,
                    skills=skills_obj,
                    tool_hooks=[mcp_audit_hook] if mcp_prefixes else None,
                )
            )
        from agno.team import Team
        from agno.team.mode import TeamMode

        mode = "tasks" if team_row.enable_planning else team_row.mode
        team = Team(
            id=f"dept:{team_row.dept_id or 0}:{team_row.code}",
            name=team_row.name,
            user_id=self.auth.user.username or "user",
            session_id=sid,
            model=model,
            members=members,
            mode=TeamMode(mode),
            max_iterations=team_row.max_iterations,
            instructions=team_row.instructions or None,
            expected_output="中文回答",
            pre_hooks=list(factory._GUARDRAILS),  # noqa: SLF001 - 复用统一输入安全策略
            markdown=True,
            add_history_to_context=True,
            add_datetime_to_context=True,
            db=__import__("app.modules.ai.chat.crud", fromlist=["_get_agno_db"])._get_agno_db(),
            compaction=(
                Compaction(
                    model=model,
                    compact_at_tokens=settings.AI_COMPACTION_AT_TOKENS,
                    compacted_token_budget=settings.AI_COMPACTION_TOKEN_BUDGET,
                )
                if settings.AI_ENABLE_COMPACTION
                else None
            ),
        )
        return team, mcp_toolkits, model, sid

    async def build_by_code(
        self, code: str, session_id: str | None = None, redis: Any = None
    ) -> tuple[Any, list[Any], Any, str]:
        """构建 Team 供 Eval Suite 等场景复用，不执行主对话。"""
        team_row = (
            await self.db.execute(
                select(AiTeamModel).where(
                    AiTeamModel.code == code,
                    AiTeamModel.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if team_row is None:
            raise CustomException(msg=f"智能团队不存在: {code}")
        return await self._build_team(team_row, session_id, redis)

    async def _run_row(
        self, team_row: AiTeamModel, message: str, session_id: str | None, redis: Any = None
    ) -> dict[str, Any]:
        team, mcp_toolkits, model, sid = await self._build_team(team_row, session_id, redis)
        result = await team.arun(input=message)
        content = str(getattr(result, "content", "") or "")
        reflections = 0
        reflection_reason = ""
        if team_row.enable_reflection and content:
            from agno.eval.agent_as_judge import AgentAsJudgeEval

            for _ in range(team_row.max_reflections):
                reflections += 1
                evaluator = AgentAsJudgeEval(
                    name="ai_team_reflection",
                    criteria=(
                        "评估回答是否准确、完整、直接解决任务、没有编造事实或越权承诺。"
                        f"原始任务：{message}"
                    ),
                    scoring_strategy="numeric",
                    threshold=7,
                    model=model,
                    db=__import__("app.modules.ai.chat.crud", fromlist=["_get_agno_db"])._get_agno_db(),
                    telemetry=False,
                    print_summary=False,
                    print_results=False,
                )
                try:
                    judged = await evaluator.arun(input=message, output=content)
                except Exception as exc:  # noqa: BLE001 - 反思失败不能吞掉主回答
                    from app.core.logger import logger

                    logger.warning("AI 团队反思评测失败，保留当前回答: {}", exc)
                    break
                first = judged.results[0] if judged and judged.results else None
                if first is None or first.passed:
                    reflection_reason = first.reason if first else ""
                    break
                reflection_reason = first.reason
                retry = (
                    f"原始任务：{message}\n\n"
                    f"上一轮回答未通过质量检查，原因：{first.reason}\n"
                    "请基于原任务修正回答，不要重复错误。"
                )
                result = await team.arun(input=retry)
                content = str(getattr(result, "content", "") or "")
        for toolkit in mcp_toolkits:
            try:
                await toolkit.close()
            except Exception:
                pass
        metrics = getattr(result, "metrics", None)
        return {
            "content": content,
            "session_id": sid,
            "team_id": team.id,
            "reflections": reflections,
            "reflection_reason": reflection_reason,
            "metrics": {
                "total_tokens": getattr(metrics, "total_tokens", 0) or 0,
                "duration": getattr(metrics, "duration", 0) or 0,
            } if metrics else None,
        }

    def _permitted_mcp_tools(self, server: AiMcpServerModel) -> list[str] | None:
        """按工具级权限过滤 MCP 白名单；无策略时保持原白名单。"""
        policies = server.tool_permissions or {}
        if not policies:
            return list(server.allowed_tools or []) or None
        if not server.allowed_tools:
            return []
        allowed: list[str] = []
        for name in server.allowed_tools:
            permission = str(policies.get(name) or "").strip()
            if not permission or getattr(self.auth.user, "is_superuser", False) or permission in (self.auth.permissions or []):
                allowed.append(name)
        return allowed

    async def _load_agents(self, team_row: AiTeamModel) -> list[AiAgentModel]:
        codes = [str(code) for code in (team_row.member_codes or [])]
        if codes:
            rows = (
                await self.db.execute(
                    select(AiAgentModel).where(
                        AiAgentModel.code.in_(codes),
                        AiAgentModel.status == 0,
                        AiAgentModel.is_deleted.is_(False),
                    )
                )
            ).scalars().all()
            by_code = {row.code: row for row in rows}
            return [by_code[code] for code in codes if code in by_code]
        # 未显式选择成员时，按部门自动组装；显式成员始终优先。
        if team_row.dept_id:
            dept_ids = await self._dept_and_children(team_row.dept_id)
            return list(
                (
                    await self.db.execute(
                        select(AiAgentModel)
                        .where(
                            AiAgentModel.dept_id.in_(dept_ids),
                            AiAgentModel.status == 0,
                            AiAgentModel.is_deleted.is_(False),
                        )
                        .order_by(AiAgentModel.id.asc())
                    )
                ).scalars().all()
            )
        return []

    async def _dept_and_children(self, dept_id: int) -> list[int]:
        from app.modules.system.dept.model import DeptModel

        rows = (
            await self.db.execute(
                select(DeptModel.id, DeptModel.parent_id).where(DeptModel.is_deleted.is_(False))
            )
        ).all()
        children: dict[int, list[int]] = {}
        for row_id, parent_id in rows:
            if parent_id is not None:
                children.setdefault(int(parent_id), []).append(int(row_id))
        result: list[int] = []
        stack = [int(dept_id)]
        while stack:
            current = stack.pop()
            if current in result:
                continue
            result.append(current)
            stack.extend(children.get(current, []))
        return result

    async def _load_mcp_servers(self, agents: list[AiAgentModel]) -> dict[str, AiMcpServerModel]:
        codes = {code for row in agents for code in (row.mcp_server_codes or [])}
        if not codes:
            return {}
        rows = (
            await self.db.execute(
                select(AiMcpServerModel).where(
                    AiMcpServerModel.code.in_(list(codes)),
                    AiMcpServerModel.is_deleted.is_(False),
                )
            )
        ).scalars().all()
        return {row.code: row for row in rows}

    async def _load_skills(self, agents: list[AiAgentModel]) -> dict[str, AiSkillModel]:
        codes = {code for row in agents for code in (row.skill_codes or [])}
        if not codes:
            return {}
        rows = (
            await self.db.execute(
                select(AiSkillModel).where(
                    AiSkillModel.code.in_(list(codes)),
                    AiSkillModel.status == 0,
                    AiSkillModel.is_deleted.is_(False),
                )
            )
        ).scalars().all()
        return {row.code: row for row in rows}


class AiMcpService(_BaseService):
    async def page(self, page_no: int, page_size: int, search: AiMcpQueryParam | None = None, order_by=None):
        result = await self._page(AiMcpCRUD(self.auth, self.db), AiMcpOutSchema, page_no, page_size, search, order_by)
        return await self._mask_page(result, "/ai/mcp", _AI_MCP_COLUMNS)

    async def detail(self, id: int) -> AiMcpOutSchema:
        obj = await AiMcpCRUD(self.auth, self.db).get_or_404(id=id)
        return await self._mask_detail(AiMcpOutSchema.model_validate(obj), "/ai/mcp", _AI_MCP_COLUMNS)

    async def create(self, data: AiMcpCreateSchema) -> AiMcpOutSchema:
        ensure_mcp_stdio_allowed(data.transport)
        obj = await AiMcpCRUD(self.auth, self.db).create(data=data)
        return AiMcpOutSchema.model_validate(obj)

    async def update(self, id: int, data: AiMcpUpdateSchema) -> AiMcpOutSchema:
        ensure_mcp_stdio_allowed(data.transport)
        obj = await AiMcpCRUD(self.auth, self.db).update(id=id, data=data)
        return AiMcpOutSchema.model_validate(obj)

    async def delete(self, ids: list[int]) -> None:
        await self._delete(AiMcpCRUD(self.auth, self.db), ids)

    async def stats(self, days: int = 7) -> dict[str, Any]:
        """从操作日志聚合 MCP 工具调用。"""
        from datetime import UTC, datetime, timedelta

        from sqlalchemy import desc, select

        from app.modules.system.log.model import OperationLogModel

        days = max(1, min(int(days or 7), 90))
        since = datetime.now(UTC) - timedelta(days=days)
        rows = (
            await self.db.execute(
                select(
                    OperationLogModel.request_path,
                    OperationLogModel.response_code,
                    OperationLogModel.process_time,
                    OperationLogModel.created_time,
                )
                .where(
                    OperationLogModel.request_path.like("/ai/tool/mcp_%"),
                    OperationLogModel.created_time >= since,
                )
                .order_by(desc(OperationLogModel.id))
                .limit(5000)
            )
        ).all()
        server_rows = (
            await self.db.execute(
                select(AiMcpServerModel.code, AiMcpServerModel.name).where(AiMcpServerModel.is_deleted.is_(False))
            )
        ).all()
        server_names = {str(code): str(name) for code, name in server_rows}
        grouped: dict[str, dict[str, Any]] = {}
        daily: dict[str, dict[str, Any]] = {}
        for request_path, response_code, process_time, created_time in rows:
            item = grouped.setdefault(
                request_path,
                {"path": request_path, "calls": 0, "success": 0, "errors": 0, "total_ms": 0.0, "last_time": None},
            )
            if created_time:
                day = created_time.date().isoformat()
                daily_item = daily.setdefault(day, {"date": day, "calls": 0, "errors": 0})
                daily_item["calls"] += 1
            item["calls"] += 1
            if response_code and 200 <= int(response_code) < 300:
                item["success"] += 1
            else:
                item["errors"] += 1
                if created_time:
                    daily.setdefault(created_time.date().isoformat(), {"date": created_time.date().isoformat(), "calls": 0, "errors": 0})["errors"] += 1
            try:
                item["total_ms"] += float(str(process_time or "0").rstrip("s")) * 1000
            except ValueError:
                pass
            if item["last_time"] is None and created_time:
                item["last_time"] = created_time.isoformat()
        items = []
        for item in grouped.values():
            raw = item["path"].removeprefix("/ai/tool/mcp_")
            server_code = "unknown"
            tool = raw
            for code in sorted(server_names, key=len, reverse=True):
                if raw == code or raw.startswith(f"{code}_"):
                    server_code = code
                    tool = raw[len(code) + 1 :] if raw.startswith(f"{code}_") else ""
                    break
            item["server_code"] = server_code
            item["server_name"] = server_names.get(server_code, "未知服务")
            item["tool"] = tool
            total = item.pop("total_ms")
            item["avg_ms"] = round(total / item["calls"], 2) if item["calls"] else 0.0
            items.append(item)
        items.sort(key=lambda item: item["calls"], reverse=True)
        return {
            "days": days,
            "total": sum(item["calls"] for item in items),
            "items": items,
            "daily": [daily[key] for key in sorted(daily.keys())],
        }

    async def test_connection(self, id: int) -> dict[str, Any]:
        """连接 MCP Server 并返回工具名；不执行任何工具。"""
        row = await AiMcpCRUD(self.auth, self.db).get_or_404(id=id)

        kwargs: dict[str, Any] = {
            "transport": row.transport,
            "include_tools": row.allowed_tools or None,
            "timeout_seconds": row.timeout_seconds,
        }
        if row.transport == "stdio":
            ensure_mcp_stdio_allowed(row.transport)
            kwargs["command"] = row.command
        else:
            try:
                await validate_outbound_url_async(row.url or "")
            except ValueError as exc:
                raise CustomException(msg=f"MCP 服务地址不安全: {exc}") from exc
            kwargs["url"] = row.url
        from agno.tools.mcp import MCPTools

        toolkit = MCPTools(**kwargs)
        try:
            await toolkit.connect()
            functions = getattr(toolkit, "functions", None) or {}
            names = sorted(functions.keys()) if isinstance(functions, dict) else []
            return {"connected": True, "tool_count": len(names), "tools": names}
        finally:
            await toolkit.close()


class AiSkillService(_BaseService):
    async def page(self, page_no: int, page_size: int, search: AiSkillQueryParam | None = None, order_by=None):
        result = await self._page(AiSkillCRUD(self.auth, self.db), AiSkillOutSchema, page_no, page_size, search, order_by)
        return await self._mask_page(result, "/ai/skill", _AI_SKILL_COLUMNS)

    async def detail(self, id: int) -> AiSkillOutSchema:
        obj = await AiSkillCRUD(self.auth, self.db).get_or_404(id=id)
        return await self._mask_detail(AiSkillOutSchema.model_validate(obj), "/ai/skill", _AI_SKILL_COLUMNS)

    async def create(self, data: AiSkillCreateSchema) -> AiSkillOutSchema:
        obj = await AiSkillCRUD(self.auth, self.db).create(data=data)
        return AiSkillOutSchema.model_validate(obj)

    async def update(self, id: int, data: AiSkillUpdateSchema) -> AiSkillOutSchema:
        obj = await AiSkillCRUD(self.auth, self.db).update(id=id, data=data)
        return AiSkillOutSchema.model_validate(obj)

    async def delete(self, ids: list[int]) -> None:
        await self._delete(AiSkillCRUD(self.auth, self.db), ids)


class AiWorkflowService(_BaseService):
    """AI Workflow 定义 CRUD 与顺序执行。"""

    async def page(self, page_no: int, page_size: int, search: AiWorkflowQueryParam | None = None, order_by=None):
        result = await self._page(AiWorkflowCRUD(self.auth, self.db), AiWorkflowOutSchema, page_no, page_size, search, order_by)
        return await self._mask_page(result, "/ai/workflow", _AI_WORKFLOW_COLUMNS)

    async def detail(self, id: int) -> AiWorkflowOutSchema:
        obj = await AiWorkflowCRUD(self.auth, self.db).get_or_404(id=id)
        return await self._mask_detail(AiWorkflowOutSchema.model_validate(obj), "/ai/workflow", _AI_WORKFLOW_COLUMNS)

    async def create(self, data: AiWorkflowCreateSchema) -> AiWorkflowOutSchema:
        obj = await AiWorkflowCRUD(self.auth, self.db).create(data=data)
        return AiWorkflowOutSchema.model_validate(obj)

    async def update(self, id: int, data: AiWorkflowUpdateSchema) -> AiWorkflowOutSchema:
        obj = await AiWorkflowCRUD(self.auth, self.db).update(id=id, data=data)
        return AiWorkflowOutSchema.model_validate(obj)

    async def delete(self, ids: list[int]) -> None:
        await self._delete(AiWorkflowCRUD(self.auth, self.db), ids)

    async def page_runs(self, page_no: int, page_size: int, search: AiWorkflowRunQueryParam | None = None, order_by=None):
        return await self._page(
            AiWorkflowRunCRUD(self.auth, self.db), AiWorkflowRunOutSchema, page_no, page_size, search, order_by
        )

    async def _save_run(
        self,
        workflow: AiWorkflowModel,
        session_id: str,
        message: str,
        status: str,
        content: str | None,
        steps: list[dict[str, Any]],
        error: str | None,
        started: float,
        agno_run_id: str | None = None,
        requirements: list[dict[str, Any]] | None = None,
    ) -> None:
        if not hasattr(self.db, "add"):
            return
        row = AiWorkflowRunModel(
            workflow_id=getattr(workflow, "id", None),
            created_id=getattr(getattr(self.auth, "user", None), "id", None),
            workflow_code=workflow.code,
            workflow_name=workflow.name,
            agno_run_id=agno_run_id,
            requirements=requirements,
            session_id=session_id,
            status=status,
            input_message=message[:50000],
            content=(content or "")[:100000],
            steps=steps,
            error=(error or "")[:5000] or None,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        self.db.add(row)
        await self.db.flush()

    async def run(self, id: int, message: str, session_id: str | None = None, redis: Any = None) -> dict[str, Any]:
        workflow = await AiWorkflowCRUD(self.auth, self.db).get_or_404(id=id)
        return await self.run_by_code(workflow.code, message, session_id, redis)

    @staticmethod
    def _condition_matches(raw: Any, text: str) -> bool:
        if not raw:
            return True
        if not isinstance(raw, dict):
            return True
        contains = str(raw.get("contains") or "").strip()
        not_contains = str(raw.get("not_contains") or "").strip()
        equals = raw.get("equals")
        if contains and contains not in text:
            return False
        if not_contains and not_contains in text:
            return False
        return not (equals is not None and text != str(equals))

    @classmethod
    def _should_run_step(cls, step: dict[str, Any], previous: str) -> bool:
        """结构化条件：contains / not_contains / equals，全部满足才执行。"""
        return cls._condition_matches(step.get("condition"), previous or "")

    @staticmethod
    def _requirement_dict(requirement: Any) -> dict[str, Any]:
        return {
            "step_id": getattr(requirement, "step_id", None),
            "step_name": getattr(requirement, "step_name", None),
            "confirmation_message": getattr(requirement, "confirmation_message", None),
            "requires_confirmation": bool(getattr(requirement, "requires_confirmation", False)),
            "requires_user_input": bool(getattr(requirement, "requires_user_input", False)),
            "requires_output_review": bool(getattr(requirement, "requires_output_review", False)),
        }

    async def _create_workflow_hitl_ticket(
        self,
        workflow: AiWorkflowModel,
        run_id: str | None,
        session_id: str,
        requirements: list[dict[str, Any]],
    ) -> None:
        """AI Workflow 暂停时创建「AI 待确认」工单，供系统工单里确认 / 拒绝。"""
        if not run_id:
            return
        from app.modules.ai.chat.hitl_ticket import create_hitl_ticket

        requirement = requirements[0] if requirements else {}
        message = requirement.get("confirmation_message") or "流程有待确认的操作"
        content = "\n".join(
            [
                "来源：AI Workflow（Agno HumanReview）",
                f"工作流：{workflow.name}（{workflow.code}）",
                f"步骤：{requirement.get('step_name') or requirement.get('step_id') or '-'}",
                f"确认提示：{message}",
                f"会话：{session_id}",
                f"运行：{run_id}",
                "处理方式：在这张工单里点「确认执行 / 拒绝」，或在 AI 助手「待确认操作」中确认。",
            ]
        )
        await create_hitl_ticket(
            self.auth,
            self.db,
            kind="workflow",
            run_id=str(run_id),
            title=f"【AI 待确认】{workflow.name}"[:200],
            summary=f"AI Workflow 待确认：{workflow.name}"[:255],
            content=content,
        )

    async def _close_workflow_hitl_ticket(self, run_id: str | None, reply: str) -> None:
        if not run_id:
            return
        from app.modules.ai.chat.hitl_ticket import close_hitl_ticket_by_mark

        await close_hitl_ticket_by_mark(
            self.auth, self.db, kind="workflow", run_id=str(run_id), approved=True, reply=reply
        )

    async def _build_engine(
        self,
        workflow: AiWorkflowModel,
        workflow_session: str,
        message: str,
        redis: Any,
    ) -> tuple[Workflow, list[dict[str, Any]], dict[str, Any]]:
        steps = workflow.steps or []
        outputs: list[dict[str, Any]] = []
        state: dict[str, Any] = {"last_success": message}
        native_steps: list[Any] = []
        has_human_review = False
        parallel_slots = asyncio.Semaphore(max(1, settings.AI_WORKFLOW_PARALLEL_MAX_CONCURRENCY))

        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                continue
            team_code = str(step.get("team_code") or "").strip()
            if not team_code and step.get("type") not in {"router", "parallel"}:
                continue
            try:
                retry = max(0, min(int(step.get("retry") or 0), 3))
            except (TypeError, ValueError):
                retry = 0
            record: dict[str, Any] = {
                "step": index + 1,
                "team_code": team_code,
                "status": "pending",
                "attempts": 0,
            }
            outputs.append(record)

            async def execute(
                step_input: StepInput,
                _step=step,
                _team_code=team_code,
                _record=record,
            ) -> StepOutput:
                base = (
                    state["last_success"]
                    or str(getattr(step_input, "previous_step_content", None) or "")
                    or message
                )
                step_message = str(_step.get("message") or "").strip() or base
                _record["attempts"] = int(_record.get("attempts") or 0) + 1
                _record["status"] = "running"
                try:
                    result = await AiTeamService(self.auth, self.db).run_by_code(
                        _team_code, step_message, workflow_session, redis
                    )
                except Exception as exc:
                    _record.update(status="failed", error=str(exc))
                    raise
                content = str(result.get("content") or "")
                state["last_success"] = content
                _record.pop("error", None)
                _record.update(status="success", content=content)
                return StepOutput(content=content)

            if step.get("type") == "parallel":
                codes = [str(item).strip() for item in (step.get("team_codes") or []) if str(item).strip()]
                if not codes:
                    continue
                branch_records = []
                branch_steps = []
                for branch_index, branch_code in enumerate(codes):
                    branch_record = {"team_code": branch_code, "status": "pending", "attempts": 0}
                    branch_records.append(branch_record)

                    async def parallel_execute(
                        _step_input: StepInput,
                        _code=branch_code,
                        _record=branch_record,
                        _message=step.get("message"),
                    ) -> StepOutput:
                        _record["attempts"] = int(_record.get("attempts") or 0) + 1
                        _record["status"] = "running"
                        try:
                            async with parallel_slots:
                                if isinstance(self.db, AsyncSession):
                                    from app.core.database import async_db_session

                                    async with async_db_session() as branch_db:
                                        result = await AiTeamService(self.auth, branch_db).run_by_code(
                                            _code, str(_message or message), workflow_session, redis
                                        )
                                else:
                                    result = await AiTeamService(self.auth, self.db).run_by_code(
                                        _code, str(_message or message), workflow_session, redis
                                    )
                        except Exception as exc:
                            _record.update(status="failed", error=str(exc))
                            raise
                        content = str(result.get("content") or "")
                        _record.pop("error", None)
                        _record.update(status="success", content=content)
                        return StepOutput(content=content)

                    branch_steps.append(Step(name=f"step_{index + 1}_branch_{branch_index + 1}", executor=parallel_execute))
                record.update(type="parallel", team_codes=codes, branches=branch_records)
                native_steps.append(
                    Parallel(*branch_steps, name=f"step_{index + 1}_parallel")
                )

                async def aggregate_parallel(
                    _step_input: StepInput, _records=branch_records
                ) -> StepOutput:
                    content = "\n\n".join(
                        str(branch.get("content") or "").strip()
                        for branch in _records
                        if branch.get("content")
                    )
                    state["last_success"] = content
                    return StepOutput(content=content)

                native_steps.append(
                    Step(name=f"step_{index + 1}_aggregate", executor=aggregate_parallel)
                )
                continue

            if step.get("type") == "router":
                def make_router_executor(
                    choice_code: str,
                    choice_cfg: dict[str, Any],
                    _step=step,
                    _record=record,
                ):
                    async def router_execute(step_input: StepInput) -> StepOutput:
                        base = (
                            state["last_success"]
                            or str(getattr(step_input, "previous_step_content", None) or "")
                            or message
                        )
                        step_message = (
                            str(choice_cfg.get("message") or "").strip()
                            or str(_step.get("message") or "").strip()
                            or base
                        )
                        _record["attempts"] = int(_record.get("attempts") or 0) + 1
                        _record["status"] = "running"
                        try:
                            result = await AiTeamService(self.auth, self.db).run_by_code(
                                choice_code, step_message, workflow_session, redis
                            )
                        except Exception as exc:
                            _record.update(status="failed", error=str(exc))
                            raise
                        content = str(result.get("content") or "")
                        state["last_success"] = content
                        _record.pop("error", None)
                        _record.update(status="success", content=content)
                        return StepOutput(content=content)

                    return router_execute

                choice_defs = [item for item in (step.get("choices") or []) if isinstance(item, dict)]
                choice_pairs: list[tuple[dict[str, Any], Step]] = []
                for choice_index, choice in enumerate(choice_defs):
                    choice_code = str(choice.get("team_code") or "").strip()
                    if not choice_code:
                        continue
                    choice_pairs.append(
                        (
                            choice,
                            Step(
                                name=f"step_{index + 1}_choice_{choice_index + 1}",
                                executor=make_router_executor(choice_code, choice),
                            ),
                        )
                    )
                default_step = None
                default_def = step.get("default")
                if isinstance(default_def, dict) and str(default_def.get("team_code") or "").strip():
                    default_step = Step(
                        name=f"step_{index + 1}_default",
                        executor=make_router_executor(
                            str(default_def.get("team_code")).strip(), default_def
                        ),
                    )
                async def router_skip(
                    step_input: StepInput,
                    _record=record,
                ) -> StepOutput:
                    base = (
                        state["last_success"]
                        or str(getattr(step_input, "previous_step_content", None) or "")
                        or message
                    )
                    _record.update(status="skipped", attempts=0)
                    return StepOutput(content=base)

                skip_step = Step(name=f"step_{index + 1}_skip", executor=router_skip)

                def selector(
                    step_input: StepInput,
                    _pairs=choice_pairs,
                    _default=default_step,
                    _skip=skip_step,
                ) -> list[Step]:
                    base = (
                        state["last_success"]
                        or str(getattr(step_input, "previous_step_content", None) or "")
                        or message
                    )
                    for choice, choice_step in _pairs:
                        condition = choice.get("when")
                        if not condition or self._condition_matches(condition, base):
                            return [choice_step]
                    return [_default or _skip]

                choices = [item[1] for item in choice_pairs]
                if default_step:
                    choices.append(default_step)
                choices.append(skip_step)
                native_steps.append(
                    Router(
                        name=f"step_{index + 1}_router",
                        choices=choices,
                        selector=selector,
                    )
                )
                continue

            if step.get("type") == "loop":
                async def loop_execute(
                    step_input: StepInput,
                    _step=step,
                    _team_code=team_code,
                    _record=record,
                ) -> StepOutput:
                    base = (
                        state["last_success"]
                        or str(getattr(step_input, "previous_step_content", None) or "")
                        or message
                    )
                    step_message = str(_step.get("message") or "").strip() or base
                    _record["attempts"] = int(_record.get("attempts") or 0) + 1
                    _record["status"] = "running"
                    try:
                        result = await AiTeamService(self.auth, self.db).run_by_code(
                            _team_code, step_message, workflow_session, redis
                        )
                    except Exception as exc:
                        _record.update(status="failed", error=str(exc))
                        raise
                    content = str(result.get("content") or "")
                    state["last_success"] = content
                    _record.pop("error", None)
                    _record.update(status="success", content=content)
                    return StepOutput(content=content)

                end_condition = None
                if isinstance(step.get("end_condition"), dict):
                    def end_condition(
                        outputs: list[StepOutput],
                        _step=step,
                    ) -> bool:
                        last = outputs[-1] if outputs else None
                        return self._condition_matches(
                            _step.get("end_condition"), str(getattr(last, "content", "") or "")
                        )

                try:
                    loop_limit = max(1, min(int(step.get("max_iterations") or 3), 20))
                except (TypeError, ValueError):
                    loop_limit = 3
                native_steps.append(
                    Loop(
                        name=f"step_{index + 1}_loop",
                        steps=[Step(name=f"step_{index + 1}_iteration", executor=loop_execute)],
                        max_iterations=loop_limit,
                        end_condition=end_condition,
                    )
                )
                continue

            review = step.get("human_review")
            human_review = None
            if isinstance(review, dict) and review.get("requires_confirmation"):
                has_human_review = True
                human_review = HumanReview(
                    requires_confirmation=True,
                    confirmation_message=str(review.get("confirmation_message") or "是否继续执行？"),
                    requires_output_review=bool(review.get("requires_output_review")),
                    output_review_message=review.get("output_review_message"),
                    timeout=review.get("timeout"),
                )
            native_step = Step(
                name=f"step_{index + 1}",
                executor=execute,
                max_retries=retry,
                skip_on_failure=bool(step.get("continue_on_error")),
                human_review=human_review,
            )
            if isinstance(step.get("condition"), dict) and step.get("condition"):
                async def skip_execute(
                    step_input: StepInput,
                    _record=record,
                ) -> StepOutput:
                    base = (
                        state["last_success"]
                        or str(getattr(step_input, "previous_step_content", None) or "")
                        or message
                    )
                    _record.update(status="skipped", attempts=0)
                    return StepOutput(content=base)

                def condition_evaluator(
                    step_input: StepInput,
                    _step=step,
                ) -> bool:
                    base = (
                        state["last_success"]
                        or str(getattr(step_input, "previous_step_content", None) or "")
                        or message
                    )
                    return self._should_run_step(_step, base)

                native_steps.append(
                    Condition(
                        name=f"step_{index + 1}_condition",
                        steps=[native_step],
                        else_steps=[Step(name=f"step_{index + 1}_skipped", executor=skip_execute)],
                        evaluator=condition_evaluator,
                    )
                )
            else:
                native_steps.append(native_step)

        if not outputs:
            raise CustomException(msg="AI Workflow 没有可执行步骤")

        db = None
        if has_human_review:
            from app.modules.ai.chat.crud import _get_agno_db

            db = _get_agno_db()
        engine = Workflow(
            id=f"ai-workflow-{workflow.code}",
            name=getattr(workflow, "name", None) or workflow.code,
            description=getattr(workflow, "description", None) or "",
            steps=native_steps,
            session_id=workflow_session,
            user_id=getattr(getattr(self.auth, "user", None), "username", None) or "user",
            db=db,
            stream=False,
        )
        return engine, outputs, state

    async def run_by_code(self, code: str, message: str, session_id: str | None = None, redis: Any = None) -> dict[str, Any]:
        workflow = (
            await self.db.execute(
                select(AiWorkflowModel).where(
                    AiWorkflowModel.code == code,
                    AiWorkflowModel.is_deleted.is_(False),
                )
            )
        ).scalar_one_or_none()
        if workflow is None:
            raise CustomException(msg=f"AI Workflow 不存在: {code}")
        if workflow.status != 0:
            raise CustomException(msg="AI Workflow 已停用")
        if not workflow.steps:
            raise CustomException(msg="AI Workflow 没有步骤")

        workflow_session = session_id or f"ai-workflow-{uuid.uuid4().hex}"
        started = time.perf_counter()
        engine, outputs, state = await self._build_engine(workflow, workflow_session, message, redis)
        try:
            result = await engine.arun(input=message, session_id=workflow_session)
        except Exception as exc:
            await self._save_run(workflow, workflow_session, message, "failed", None, outputs, str(exc), started)
            raise

        requirements = list(getattr(result, "step_requirements", None) or [])
        if getattr(result, "is_paused", False):
            await self._save_run(
                workflow,
                workflow_session,
                message,
                "paused",
                state["last_success"],
                outputs,
                None,
                started,
                agno_run_id=getattr(result, "run_id", None),
                requirements=[self._requirement_dict(item) for item in requirements],
            )
            await self._create_workflow_hitl_ticket(
                workflow,
                getattr(result, "run_id", None),
                workflow_session,
                [self._requirement_dict(item) for item in requirements],
            )
            return {
                "workflow_code": code,
                "session_id": workflow_session,
                "status": "paused",
                "content": state["last_success"],
                "steps": outputs,
                "run_id": getattr(result, "run_id", None),
                "requirements": [self._requirement_dict(item) for item in requirements],
            }

        for item in outputs:
            if item.get("type") == "parallel":
                branches = item.get("branches") or []
                if any(branch.get("status") == "failed" for branch in branches):
                    item["status"] = "failed"
                elif branches and all(branch.get("status") == "success" for branch in branches):
                    item["status"] = "success"
        failed = any(item.get("status") == "failed" for item in outputs)
        status = "partial" if failed else "success"
        await self._save_run(
            workflow,
            workflow_session,
            message,
            status,
            state["last_success"],
            outputs,
            None,
            started,
            agno_run_id=getattr(result, "run_id", None),
        )
        return {
            "workflow_code": code,
            "session_id": workflow_session,
            "status": status,
            "content": state["last_success"],
            "steps": outputs,
        }

    async def resume(
        self,
        id: int,
        run_id: str,
        session_id: str,
        step_id: str,
        confirmed: bool = True,
        redis: Any = None,
    ) -> dict[str, Any]:
        workflow = await AiWorkflowCRUD(self.auth, self.db).get_or_404(id=id)
        runs = await AiWorkflowRunCRUD(self.auth, self.db).get_list(
            search={"agno_run_id": run_id, "status": "paused"},
            order_by=[{"id": "desc"}],
        )
        run = runs[0] if runs else None
        if run is None:
            raise ValueError("AI Workflow 待确认记录不存在或已处理")
        if run.workflow_id != id:
            raise ValueError("AI Workflow 待确认记录与当前工作流不匹配")
        if run.session_id != session_id:
            raise ValueError("AI Workflow 待确认记录与会话不匹配")
        step_ids = {
            str(item.get("step_id"))
            for item in (run.requirements or [])
            if isinstance(item, dict) and item.get("step_id")
        }
        if step_id not in step_ids:
            raise ValueError("AI Workflow 待确认步骤不匹配")
        started = time.perf_counter()
        engine, outputs, state = await self._build_engine(workflow, session_id, "", redis)
        try:
            result = await engine.acontinue_run(
                run_id=run_id,
                session_id=session_id,
                step_requirements=[StepRequirement(step_id=step_id, confirmed=confirmed)],
            )
        except Exception as exc:
            await self._save_run(workflow, session_id, "", "failed", None, outputs, str(exc), started)
            raise

        # 恢复已成功完成，旧暂停项不再进入待确认列表；若再次暂停，由下方 _save_run 写入新记录。
        run.status = "resumed"
        await self.db.flush()

        requirements = list(getattr(result, "step_requirements", None) or [])
        if getattr(result, "is_paused", False):
            new_run_id = getattr(result, "run_id", run_id) or run_id
            await self._save_run(
                workflow,
                session_id,
                "",
                "paused",
                state["last_success"],
                outputs,
                None,
                started,
                agno_run_id=new_run_id,
                requirements=[self._requirement_dict(item) for item in requirements],
            )
            await self._close_workflow_hitl_ticket(run_id, "已确认上一步；流程进入下一步，仍待确认")
            await self._create_workflow_hitl_ticket(
                workflow,
                new_run_id,
                session_id,
                [self._requirement_dict(item) for item in requirements],
            )
            return {
                "workflow_code": workflow.code,
                "session_id": session_id,
                "status": "paused",
                "content": state["last_success"],
                "steps": outputs,
                "run_id": getattr(result, "run_id", run_id),
                "requirements": [self._requirement_dict(item) for item in requirements],
            }

        failed = any(item.get("status") == "failed" for item in outputs)
        status = "partial" if failed else "success"
        await self._save_run(
            workflow,
            session_id,
            "",
            status,
            state["last_success"],
            outputs,
            None,
            started,
            agno_run_id=getattr(result, "run_id", run_id),
        )
        await self._close_workflow_hitl_ticket(
            getattr(result, "run_id", run_id) or run_id, "已确认并恢复 AI Workflow"
        )
        return {
            "workflow_code": workflow.code,
            "session_id": session_id,
            "status": status,
            "content": state["last_success"],
            "steps": outputs,
        }
