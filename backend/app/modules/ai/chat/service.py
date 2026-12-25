import asyncio
import inspect
import json
import time
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

import httpx
from agno.exceptions import InputCheckError
from agno.run.base import RunStatus
from agno.run.team import RunPausedEvent, TeamRunOutput
from agno.session.team import TeamSession
from agno.team import Team
from redis.asyncio import Redis

from app.common.enums import RET, RedisInitKeyConfig
from app.config.setting import settings
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.redis_crud import RedisCURD
from app.modules.ai.mcp_policy import ensure_mcp_stdio_allowed
from app.utils.ai_factory import AgnoFactory
from app.utils.crypto_util import CryptoUtil
from app.utils.ssrf_guard import validate_outbound_url_async

from .crud import TEAM_ID, ChatSessionCRUD
from .rate_limit import record_ai_chat_token_usage
from .schema import (
    AiModelConfigSchema,
    AiModelConfigUpdateSchema,
    AiReadinessSchema,
    ChatMode,
    ChatQuerySchema,
    ChatSessionCreateSchema,
    ChatSessionOutSchema,
    ChatSessionQueryParam,
    ChatSessionUpdateSchema,
    ReadinessStatus,
)

# 导航建议：页面关键词/匹配词 -> 路由
_NAVIGATION_ROUTES: list[tuple[tuple[str, ...], str, str]] = [
    (("用户管理", "用户"), "/system/user", "用户管理"),
    (("角色管理", "角色"), "/system/role", "角色管理"),
    (("菜单管理", "菜单"), "/system/menu", "菜单管理"),
    (("部门管理", "部门"), "/system/dept", "部门管理"),
    (("字典管理", "字典"), "/system/dict", "字典管理"),
    (("系统日志", "日志"), "/system/log", "系统日志"),
]
_NAVIGATION_KEYWORDS = ("跳转", "打开", "进入", "前往", "去", "浏览", "查看")

_GUARDRAIL_MARKERS = (
    "potential jailbreaking or prompt injection detected",
    "potential pii detected",
)
_GUARDRAIL_MESSAGE = "输入内容未通过安全校验：请移除提示词注入或敏感个人信息后重试。"


def _is_guardrail_block(text: str) -> bool:
    lowered = (text or "").lower()
    return any(marker in lowered for marker in _GUARDRAIL_MARKERS)

# 流式工具进度控制标记：前端收到后只更新状态，不写入消息正文
_TOOL_START = "\x1eTOOL_START:"
_TOOL_END = "\x1eTOOL_END\x1e"
# 回答结束时告知前端服务端消息 ID（供 👍/👎 反馈与评测回溯，不写入消息正文）
_MESSAGE_ID_START = "\x1eMESSAGE_ID:"
_MESSAGE_ID_END = "\x1e"


def _session_to_dict(session: TeamSession | dict[str, Any]) -> dict[str, Any]:
    """将 TeamSession 对象或原始字典统一为会话字典"""
    if isinstance(session, dict):
        return session
    if hasattr(session, "to_dict"):
        return session.to_dict()
    return {
        "session_id": getattr(session, "session_id", ""),
        "agent_id": getattr(session, "agent_id", None),
        "team_id": getattr(session, "team_id", None),
        "workflow_id": getattr(session, "workflow_id", None),
        "user_id": getattr(session, "user_id", None),
        "session_data": getattr(session, "session_data", None),
        "metadata": getattr(session, "metadata", None),
        "runs": getattr(session, "runs", []),
        "summary": getattr(session, "summary", None),
        "created_at": getattr(session, "created_at", None),
        "updated_at": getattr(session, "updated_at", None),
    }


def _normalize_runs(runs: Any) -> list[dict[str, Any]]:
    """deserialize=False 时 runs 可能是 JSON 字符串，统一为字典列表"""
    if isinstance(runs, str):
        try:
            runs = json.loads(runs)
        except (json.JSONDecodeError, TypeError):
            return []
    return runs if isinstance(runs, list) else []


def _extract_messages(runs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """从 runs 中提取用户与助手消息"""
    messages = []
    for run in runs:
        if not isinstance(run, dict):
            continue
        run_messages = run.get("messages", [])
        if isinstance(run_messages, list):
            for msg in run_messages:
                if isinstance(msg, dict) and msg.get("role") in ("user", "assistant"):
                    messages.append(
                        {
                            "id": msg.get("id"),
                            "role": msg["role"],
                            "content": msg.get("content", ""),
                            "created_at": msg.get("created_at"),
                        },
                    )
    return messages


def _aggregate_run_metrics(runs: list[dict[str, Any]]) -> dict[str, Any]:
    """汇总 Agno run metrics，供会话详情/前端展示。"""
    totals = {
        "run_count": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "reasoning_tokens": 0,
        "cache_read_tokens": 0,
        "duration": 0.0,
    }
    for run in runs:
        metrics = run.get("metrics") if isinstance(run, dict) else None
        if not isinstance(metrics, dict):
            continue
        totals["run_count"] += 1
        for key in (
            "input_tokens",
            "output_tokens",
            "total_tokens",
            "reasoning_tokens",
            "cache_read_tokens",
        ):
            value = metrics.get(key)
            if isinstance(value, (int, float)):
                totals[key] += value
        duration = metrics.get("duration")
        if isinstance(duration, (int, float)):
            totals["duration"] += float(duration)
    if totals["run_count"]:
        totals["duration"] = round(totals["duration"], 3)
        totals["avg_duration"] = round(totals["duration"] / totals["run_count"], 3)
    else:
        totals["duration"] = 0.0
        totals["avg_duration"] = 0.0
    return totals


def _extract_total_tokens(metrics: Any) -> int:
    """从 Agno RunMetrics 中提取总 Token 数，异常结构按 0 计。"""
    if metrics is None:
        return 0
    value = metrics.get("total_tokens") if isinstance(metrics, dict) else getattr(metrics, "total_tokens", 0)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return 0
    return max(int(value), 0)


def _unix_to_datetime(timestamp: int | None) -> str | None:
    """将Unix时间戳转换为日期时间字符串"""
    if timestamp is None:
        return None
    try:
        return datetime.fromtimestamp(timestamp).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, OSError):
        return None


def _memory_disabled(metadata: Any) -> bool:
    """旧会话缺字段时继承；异常元数据不能静默恢复记忆。"""
    if metadata is None:
        return False
    if isinstance(metadata, str):
        try:
            metadata = json.loads(metadata)
        except ValueError:
            return True
    return not isinstance(metadata, dict) or metadata.get("disable_memory", False) is not False


def _format_session_data(session: TeamSession | dict[str, Any], with_messages: bool = True) -> dict[str, Any]:
    """格式化会话数据，补充前端需要的字段。

    列表场景 with_messages=False：不展开消息正文，仅返回消息条数；
    详情场景 with_messages=True：返回完整消息列表。
    """
    session_dict = _session_to_dict(session)
    runs = _normalize_runs(session_dict.get("runs"))
    messages = _extract_messages(runs) if with_messages else []

    session_data = session_dict.get("session_data")
    if isinstance(session_data, str):
        try:
            session_data = json.loads(session_data)
        except (json.JSONDecodeError, TypeError):
            session_data = {}
    session_data = session_data if isinstance(session_data, dict) else {}
    session_name = session_data.get("session_name")

    result = {
        **session_dict,
        "session_data": session_data,
        "disable_memory": _memory_disabled(session_dict.get("metadata")),
        "id": session_dict.get("session_id"),
        "title": session_name or str(session_dict.get("session_id", ""))[:8] or "未命名会话",
        "created_time": _unix_to_datetime(session_dict.get("created_at")),
        "updated_time": _unix_to_datetime(session_dict.get("updated_at")),
        "message_count": (
            len(messages)
            if with_messages
            else (
                int(session_dict["run_count"])
                if isinstance(session_dict.get("run_count"), int)
                else len(runs)
            )
        ),
        "messages": messages,
        "metrics": _aggregate_run_metrics(runs),
        "agent_code": session_data.get("agent_code"),
        "agent_name": session_data.get("agent_name"),
        "mode": session_data.get("mode") or "project",
        "skill_codes": session_data.get("skill_codes") or [],
        "mcp_server_codes": session_data.get("mcp_server_codes") or [],
    }

    # summary 可能是 SessionSummary 对象，提取其 summary 字段
    summary = session_dict.get("summary")
    if isinstance(summary, dict):
        result["summary"] = summary.get("summary")
    elif summary is not None and not isinstance(summary, str):
        result["summary"] = str(summary)

    return result


async def _ensure_session(crud: ChatSessionCRUD, session_id: str | None) -> str:
    """会话 ID 为空时创建新会话，返回可用的会话 ID"""
    if session_id:
        return session_id
    session = await crud.create(data=ChatSessionCreateSchema(title="新对话"))
    return session.session_id


async def _close_chat_client(agent: Any) -> None:
    for model in (getattr(agent, "model", None), getattr(agent, "reasoning_model", None)):
        client = getattr(model, "async_client", None)
        if client is not None:
            await client.close()
        elif getattr(model, "http_client", None) is not None:
            await model.http_client.aclose()


class ChatService:
    """聊天会话管理模块服务层"""

    def __init__(self, auth: AuthSchema, redis: Any | None = None) -> None:
        self.auth = auth
        self.redis = redis
        self._stream_run_id: str | None = None

    async def _record_token_usage(self, total_tokens: int) -> None:
        """把本轮 Token 用量计入用户当日配额；没有 Redis 或用户信息时跳过。"""
        if total_tokens <= 0 or self.redis is None:
            return
        user_id = getattr(getattr(self.auth, "user", None), "id", None)
        if user_id is None:
            return
        await record_ai_chat_token_usage(self.redis, user_id, total_tokens)

    async def cancel_stream(self) -> None:
        """先通知 Team 及其成员；取消 asyncio 任务后 Agno 会清除运行注册。"""
        if run_id := self._stream_run_id:
            try:
                await Team.acancel_run(run_id)
            except Exception:
                logger.warning("Agno 运行取消通知失败: run_id={}", run_id)

    async def _prepare_chat(
        self, crud: ChatSessionCRUD, sid: str, *, mode: ChatMode | None, agent_code: str | None,
        skill_codes: list[str] | None, mcp_server_codes: list[str] | None, use_tools: bool,
    ) -> tuple[str, dict[str, Any] | None, dict[str, Any]]:
        """同一次读取中恢复当前用户的配置；校验通过后一次写回，不保存专家派生项。"""
        session = await crud.get_by_id(sid)
        if session is None:
            raise CustomException(msg="会话不存在", code=RET.NOT_FOUND.code)
        data = session.session_data or {}
        if isinstance(data, str):
            data = json.loads(data)
        selected_mode = mode or data.get("mode") or "project"
        requested = data.get("agent_code") if agent_code is None else agent_code
        config = await self._load_agent_config(requested)
        if requested and config is None:
            raise CustomException(msg="所选智能体不存在、已停用或没有使用权限", code=RET.FORBIDDEN.code)
        skills = list(dict.fromkeys((data.get("skill_codes") or []) if skill_codes is None else skill_codes))
        servers = list(dict.fromkeys((data.get("mcp_server_codes") or []) if mcp_server_codes is None else mcp_server_codes))
        extensions = await self._build_agent_extensions(config, sid, use_tools, servers, skills)
        extensions["enable_memory"] = False if _memory_disabled(getattr(session, "metadata", None)) else None
        updated = {**data, "mode": selected_mode, "skill_codes": skills, "mcp_server_codes": servers}
        if config:
            updated.update(agent_code=config["code"], agent_name=config["name"])
        else:
            updated.pop("agent_code", None)
            updated.pop("agent_name", None)
        if updated != data:
            session.session_data = updated
            try:
                if await crud.db.upsert_session(session=session) is None:
                    raise RuntimeError("会话配置保存失败")
            except BaseException:
                await self._close_mcp_toolkits(extensions["mcp_toolkits"])
                raise
        return selected_mode, config, extensions

    async def chat_query(
        self,
        query: ChatQuerySchema,
        stop_event: asyncio.Event | None = None,
        model_config: dict[str, Any] | None = None,
    ) -> AsyncGenerator[str | None, Any]:
        """流式 AI 对话"""
        crud = ChatSessionCRUD(self.auth)
        # 会话创建失败属于业务异常，直接抛出由连接层处理
        session_id = await _ensure_session(crud, query.session_id)

        message = (query.message or "").strip()
        if not message:
            yield "请输入消息内容"
            return

        extensions = {"mcp_toolkits": []}
        try:
            mode, agent_config, extensions = await self._prepare_chat(
                crud, session_id, mode=query.mode, agent_code=query.agent_code, skill_codes=query.skill_codes,
                mcp_server_codes=query.mcp_server_codes, use_tools=query.use_tools,
            )
            allowed_tools = set(agent_config.get("tool_keys") or []) if agent_config else None
            tools = self._chat_tools(query.use_tools, session_id=session_id, allowed_tools=allowed_tools, agent_code=(agent_config or {}).get("code"))
            agent = AgnoFactory().create_agent(
                chat_retry=True,
                user_id=self.auth.user.username or "user",
                team_id=TEAM_ID,
                session_id=session_id,
                db=crud.db,
                model_config=model_config,
                tools=tools,
                agent_tools=[*tools, *extensions["mcp_tools"]],
                agent_skills=extensions["skills"],
                agent_tool_hooks=extensions["tool_hooks"] or None,
                mode=mode,
                agent_config=agent_config,
                enable_memory=extensions.get("enable_memory"),
            )
        except CustomException as exc:
            await self._close_mcp_toolkits(extensions["mcp_toolkits"])
            yield exc.msg
            return
        except Exception as exc:
            logger.error(f"专家技能/MCP 加载失败: {exc}", exc_info=True)
            await self._close_mcp_toolkits(extensions["mcp_toolkits"])
            yield "专家技能或 MCP 加载失败，请检查配置"
            return

        logger.info("开始流式生成: session_id={} message={!r}", session_id, message[:80])
        chunk_count = 0
        run_id = str(uuid.uuid4())
        self._stream_run_id = run_id
        stream = None
        token_usage = 0
        try:
            stream = agent.arun(input=message, stream=True, run_id=run_id)
            if hasattr(stream, "__aiter__"):
                async for chunk in stream:  # type: ignore[union-attr]
                    if stop_event is not None and stop_event.is_set():
                        logger.info("用户主动停止生成: session_id={}", session_id)
                        return
                    event = str(getattr(chunk, "event", "") or "")
                    metrics = getattr(chunk, "metrics", None)
                    if metrics is not None:
                        token_usage = max(token_usage, _extract_total_tokens(metrics))
                    if event in {"TeamRunError", "RunError"}:
                        yield "抱歉，AI 服务暂时不可用，请稍后重试"
                        return
                    if isinstance(chunk, RunPausedEvent) or event in {"TeamRunPaused", "RunPaused"}:
                        from app.modules.ai.tools.write_tools import save_paused_approval

                        saved = await save_paused_approval(
                            self.redis,
                            self.auth,
                            run_id=getattr(chunk, "run_id", None),
                            session_id=getattr(chunk, "session_id", None) or session_id,
                            requirements=list(getattr(chunk, "requirements", None) or []),
                            model_config=model_config,
                        )
                        if saved:
                            yield "\n\n操作已暂停，等待确认。"
                        return
                    if event in {"TeamToolCallStarted", "ToolCallStarted"}:
                        tool = getattr(chunk, "tool", None)
                        name = getattr(tool, "tool_name", None) or "工具"
                        yield f"{_TOOL_START}{name}{_TOOL_END}"
                        continue
                    if event in {
                        "TeamToolCallCompleted",
                        "ToolCallCompleted",
                        "TeamToolCallError",
                        "ToolCallError",
                    }:
                        yield _TOOL_END
                        continue
                    # 完成事件可能再次携带完整回答；前面已通过 RunContent 增量输出，
                    # 这里跳过，避免同一回答重复两遍。
                    if event in {"TeamRunCompleted", "RunCompleted"}:
                        continue
                    if chunk and getattr(chunk, "content", None):
                        chunk_count += 1
                        text = str(chunk.content)
                        if _is_guardrail_block(text):
                            yield _GUARDRAIL_MESSAGE
                            return
                        yield text
            else:
                # 兼容非流式直接返回结果的场景
                result: Any = stream
                if result and getattr(result, "content", None):
                    yield str(result.content)
        except (asyncio.CancelledError, GeneratorExit):
            logger.info("生成任务被取消: session_id={}", session_id)
            raise
        except InputCheckError:
            logger.warning("AI 输入未通过安全校验: session_id={}", session_id)
            yield "输入内容未通过安全校验：请移除提示词注入或敏感个人信息后重试。"
            return
        except Exception as e:
            logger.error(f"流式生成失败: {e}", exc_info=True)
            yield "抱歉，AI 服务暂时不可用，请稍后重试"
            return
        finally:
            self._stream_run_id = None
            try:
                if hasattr(stream, "aclose"):
                    await stream.aclose()
            finally:
                await _close_chat_client(agent)
                await self._close_mcp_toolkits(extensions["mcp_toolkits"])
                await self._record_token_usage(token_usage)

        logger.info("流式生成结束: session_id={} chunk_count={}", session_id, chunk_count)

        # 把本次回答的服务端消息 ID 告知前端，便于 👍/👎 反馈与评测回溯。
        try:
            session = await self.get_session(session_id)
            assistant_messages = [
                item
                for item in (session.messages or [])
                if getattr(item, "role", "") == "assistant" and getattr(item, "id", None)
            ]
            if assistant_messages:
                yield f"{_MESSAGE_ID_START}{assistant_messages[-1].id}{_MESSAGE_ID_END}"
        except Exception as exc:
            logger.warning("发送回答消息ID失败: session_id={} error={}", session_id, exc)

    def _chat_tools(
        self,
        enabled: bool,
        session_id: str | None = None,
        allowed_tools: set[str] | None = None,
        agent_code: str | None = None,
    ) -> list[Any]:
        """按工具权限逐项授权；关闭时不注入任何工具。

        每个工具在注册表里声明自己的接口权限，构建函数负责过滤；
        指定专家时再叠加专家工具白名单；写工具只暴露 proposal，真正执行走确认接口。
        """
        if not enabled:
            return []
        if self.auth is None or getattr(self.auth, "user", None) is None:
            return []
        from app.modules.ai.tools.audit import audit_tool
        from app.modules.ai.tools.registry import build_readonly_tools
        from app.modules.ai.tools.write_tools import build_native_tools

        readonly_specs = build_readonly_tools(self.auth, self.redis, agent_code=agent_code)
        if allowed_tools is not None:
            readonly_specs = [spec for spec in readonly_specs if spec.name in allowed_tools]
        readonly = [
            audit_tool(spec, self.auth, session_id=session_id)
            for spec in readonly_specs
        ]
        native = build_native_tools(self.auth, session_id=session_id, agent_code=agent_code)
        if allowed_tools is not None:
            native = [tool for tool in native if getattr(tool, "name", None) in allowed_tools]
        return [*readonly, *native]

    async def _build_agent_extensions(
        self,
        agent_config: dict[str, Any] | None,
        session_id: str,
        enable_mcp_tools: bool,
        extra_mcp_codes: list[str] | None = None,
        extra_skill_codes: list[str] | None = None,
    ) -> dict[str, Any]:
        """加载专家技能与 MCP 工具；支持临时追加选择的 MCP 服务。"""
        empty: dict[str, Any] = {
            "skills": None,
            "mcp_tools": [],
            "mcp_toolkits": [],
            "tool_hooks": [],
        }
        permissions = set(getattr(self.auth, "permissions", None) or [])
        if not getattr(self.auth.user, "is_superuser", False) and "*:*:*" not in permissions:
            if extra_skill_codes and "module_task:ai:skill:query" not in permissions:
                raise CustomException(msg="无权选择技能", code=RET.FORBIDDEN.code)
            if extra_mcp_codes and "module_task:ai:mcp:query" not in permissions:
                raise CustomException(msg="无权选择 MCP 服务", code=RET.FORBIDDEN.code)
        config = agent_config or {}
        skill_codes = list(dict.fromkeys([*(config.get("skill_codes") or []), *(extra_skill_codes or [])]))
        mcp_codes = list(dict.fromkeys([*(config.get("mcp_server_codes") or []), *(extra_mcp_codes or [])]))
        if not skill_codes and not mcp_codes:
            return empty

        from sqlalchemy import select

        from app.core.database import async_db_session
        from app.modules.ai.management.model import AiMcpServerModel, AiSkillModel

        skill_rows = []
        mcp_rows = []
        async with async_db_session() as db:
            if skill_codes:
                skill_rows = list(
                    (
                        await db.execute(
                            select(AiSkillModel).where(
                                AiSkillModel.code.in_(skill_codes),
                                AiSkillModel.status == 0,
                                AiSkillModel.is_deleted.is_(False),
                            )
                        )
                    ).scalars().all()
                )
            if mcp_codes:
                mcp_rows = list(
                    (
                        await db.execute(
                            select(AiMcpServerModel).where(
                                AiMcpServerModel.code.in_(mcp_codes),
                                AiMcpServerModel.status == 0,
                                AiMcpServerModel.is_deleted.is_(False),
                            )
                        )
                    ).scalars().all()
                )

        if set(extra_skill_codes or []) - {row.code for row in skill_rows}:
            raise CustomException(msg="所选技能不存在或已停用")
        if set(extra_mcp_codes or []) - {row.code for row in mcp_rows}:
            raise CustomException(msg="所选 MCP 服务不存在或已停用")

        if skill_rows:
            from agno.skills import Skills

            from app.modules.ai.management.skill_loader import DbSkillLoader

            empty["skills"] = Skills([DbSkillLoader(skill_rows)])

        if not enable_mcp_tools or not mcp_rows:
            return empty

        from agno.tools.mcp import MCPTools

        from app.modules.ai.tools.audit import write_tool_audit
        from app.modules.ai.tools.registry import current_tool_auth

        mcp_by_code = {row.code: row for row in mcp_rows}
        prefixes: set[str] = set()
        for code in mcp_codes:
            server = mcp_by_code.get(code)
            if server is None:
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
            confirm_tools = [name for name in (getattr(server, "confirm_tools", None) or []) if name]
            if confirm_tools:
                # Agno 的 requires_confirmation_tools 用工具原始名（未加 mcp_<code>_ 前缀）。
                kwargs["requires_confirmation_tools"] = confirm_tools
            prefix = f"mcp_{server.code}"
            prefixes.add(prefix)
            toolkit = MCPTools(**kwargs, tool_name_prefix=prefix)
            empty["mcp_toolkits"].append(toolkit)
            empty["mcp_tools"].append(toolkit)

        if prefixes:
            async def mcp_audit_hook(
                function_name: str,
                function_call: Any,
                arguments: dict[str, Any],
            ) -> Any:
                if not function_name.startswith("mcp_"):
                    result = function_call(**arguments)
                    return await result if inspect.isawaitable(result) else result
                started = time.perf_counter()
                try:
                    matches = [code for code in mcp_by_code if function_name.startswith(f"mcp_{code}_")]
                    if len(matches) != 1 or f"mcp_{matches[0]}" not in prefixes:
                        raise PermissionError("MCP 工具来源不明确")
                    code = matches[0]
                    original = function_name.removeprefix(f"mcp_{code}_")
                    current = await current_tool_auth(self.auth.user.id, "module_task:ai:chat:query")
                    if config.get("code"):
                        latest_config = await ChatService(current, self.redis)._load_agent_config(config["code"])
                        if not latest_config or (code not in (extra_mcp_codes or []) and code not in (latest_config.get("mcp_server_codes") or [])):
                            raise PermissionError("智能体未授权该 MCP 服务")
                    if code in (extra_mcp_codes or []) and not current.user.is_superuser and not (
                        {"*:*:*", "module_task:ai:mcp:query"} & set(current.permissions or [])
                    ):
                        raise PermissionError("无权选择 MCP 服务")
                    async with async_db_session() as db:
                        latest = (await db.execute(select(AiMcpServerModel).where(
                            AiMcpServerModel.code == code,
                            AiMcpServerModel.status == 0,
                            AiMcpServerModel.is_deleted.is_(False),
                        ))).scalar_one_or_none()
                    if latest is None or any(
                        getattr(latest, key, None) != getattr(mcp_by_code[code], key, None)
                        for key in ("id", "transport", "command", "url", "confirm_tools")
                    ):
                        raise PermissionError("MCP 服务已变更")
                    allowed = ChatService(current, self.redis)._permitted_mcp_tools(latest)
                    if not original or (allowed is not None and original not in allowed):
                        raise PermissionError("MCP 工具未授权")
                    result = function_call(**arguments)
                    if inspect.isawaitable(result):
                        result = await result
                except (Exception, asyncio.CancelledError) as exc:
                    await write_tool_audit(
                        self.auth,
                        tool_name=function_name,
                        arguments=arguments,
                        result=None,
                        elapsed=time.perf_counter() - started,
                        error=type(exc).__name__,
                        session_id=session_id,
                    )
                    if isinstance(exc, asyncio.CancelledError):
                        raise
                    from agno.exceptions import StopAgentRun

                    raise StopAgentRun("MCP 工具执行未完成") from None
                await write_tool_audit(
                    self.auth,
                    tool_name=function_name,
                    arguments=arguments,
                    result=result,
                    elapsed=time.perf_counter() - started,
                    session_id=session_id,
                )
                return result

            empty["tool_hooks"] = [mcp_audit_hook]
        return empty

    def _permitted_mcp_tools(self, server: Any) -> list[str] | None:
        """按 MCP 工具级权限过滤白名单；与团队/工作流路径保持一致。"""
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

    @staticmethod
    async def _close_mcp_toolkits(toolkits: list[Any]) -> None:
        for toolkit in toolkits:
            try:
                await toolkit.close()
            except Exception:  # noqa: BLE001 - 清理失败不能覆盖主回答
                pass

    async def _load_agent_config(self, agent_code: str | None) -> dict[str, Any] | None:
        """加载专家配置并校验状态/可见性；只用于当前对话的指令和工具白名单。"""
        code = (agent_code or "").strip()
        if not code:
            return None
        from sqlalchemy import select

        from app.core.database import async_db_session
        from app.modules.ai.management.model import AiAgentModel
        from app.modules.system.user.model import UserRolesModel

        async with async_db_session() as db:
            row = (
                await db.execute(
                    select(AiAgentModel).where(
                        AiAgentModel.code == code,
                        AiAgentModel.status == 0,
                        AiAgentModel.is_deleted.is_(False),
                    )
                )
            ).scalar_one_or_none()
            if row is None:
                return None
            is_superuser = bool(getattr(self.auth.user, "is_superuser", False))
            if row.visibility == "admin" and not is_superuser:
                return None
            if row.visibility == "roles" and not is_superuser:
                role_ids = set(row.role_ids or [])
                if not role_ids:
                    return None
                user_roles = set(
                    (
                        await db.execute(
                            select(UserRolesModel.role_id).where(
                                UserRolesModel.user_id == self.auth.user.id
                            )
                        )
                    ).scalars()
                )
                if not (role_ids & user_roles):
                    return None
            return {
                "code": row.code,
                "name": row.name,
                "description": row.description,
                "instructions": row.instructions,
                "tool_keys": list(row.tool_keys or []),
                "skill_codes": list(row.skill_codes or []),
                "mcp_server_codes": list(row.mcp_server_codes or []),
            }

    async def chat_non_stream(
        self,
        message: str,
        session_id: str | None,
        model_config: dict[str, Any] | None = None,
        use_tools: bool = False,
        mode: ChatMode | None = None,
        agent_code: str | None = None,
        mcp_server_codes: list[str] | None = None,
        skill_codes: list[str] | None = None,
    ) -> dict[str, Any]:
        """非流式 AI 对话"""
        crud = ChatSessionCRUD(self.auth)
        sid = await _ensure_session(crud, session_id)

        extensions = {"mcp_toolkits": []}
        agent = None
        try:
            mode, agent_config, extensions = await self._prepare_chat(
                crud, sid, mode=mode, agent_code=agent_code, skill_codes=skill_codes,
                mcp_server_codes=mcp_server_codes, use_tools=use_tools,
            )
            allowed_tools = set(agent_config.get("tool_keys") or []) if agent_config else None
            tools = self._chat_tools(use_tools, session_id=sid, allowed_tools=allowed_tools, agent_code=(agent_config or {}).get("code"))
            agent = AgnoFactory().create_agent(
                chat_retry=True,
                user_id=self.auth.user.username or "user",
                team_id=TEAM_ID,
                session_id=sid,
                db=crud.db,
                model_config=model_config,
                tools=tools,
                agent_tools=[*tools, *extensions["mcp_tools"]],
                agent_skills=extensions["skills"],
                agent_tool_hooks=extensions["tool_hooks"] or None,
                mode=mode,
                agent_config=agent_config,
                enable_memory=extensions.get("enable_memory"),
            )
            response: TeamRunOutput = await agent.arun(input=message)
            if getattr(response, "status", None) == RunStatus.error:
                raise RuntimeError("模型请求失败")
            await self._record_token_usage(_extract_total_tokens(getattr(response, "metrics", None)))
        except CustomException:
            raise
        except InputCheckError:
            logger.warning("AI 输入未通过安全校验: session_id={}", sid)
            return {
                "response": "输入内容未通过安全校验：请移除提示词注入或敏感个人信息后重试。",
                "session_id": sid,
                "function_calls": None,
                "action": None,
            }
        except Exception as e:
            logger.error(f"非流式对话失败: {e}", exc_info=True)
            return {
                "response": "抱歉，AI 服务暂时不可用，请稍后重试",
                "session_id": sid,
                "function_calls": None,
                "action": None,
            }
        finally:
            await _close_chat_client(agent)
            await self._close_mcp_toolkits(extensions["mcp_toolkits"])

        if getattr(response, "is_paused", False):
            from app.modules.ai.tools.write_tools import save_paused_approval

            await save_paused_approval(
                self.redis,
                self.auth,
                run_id=getattr(response, "run_id", None),
                session_id=getattr(response, "session_id", None) or sid,
                requirements=list(getattr(response, "requirements", None) or []),
                model_config=model_config,
            )
            return {
                "response": "操作已暂停，等待确认。",
                "session_id": sid,
                "function_calls": None,
                "action": None,
            }

        response_text = response.content if response and response.content else ""
        if _is_guardrail_block(str(response_text)):
            response_text = _GUARDRAIL_MESSAGE
        action = self._extract_action(response_text) if response_text else None

        return {
            "response": response_text,
            "session_id": sid,
            "function_calls": None,
            "action": action,
        }

    @staticmethod
    def _extract_action(response_text: str) -> dict[str, Any] | None:
        """从响应文本中提取结构化动作：优先解析 JSON 指令，其次解析页面导航建议"""
        text = response_text.strip()
        try:
            if text.startswith("{") and text.endswith("}"):
                return json.loads(text)
            if "```json" in text:
                json_start = text.find("```json") + 7
                json_end = text.find("```", json_start)
                if json_end > json_start:
                    return json.loads(text[json_start:json_end].strip())
        except (json.JSONDecodeError, TypeError):
            pass
        return ChatService._parse_action_from_response(response_text)

    @staticmethod
    def _parse_action_from_response(response_text: str) -> dict[str, Any] | None:
        """从响应文本中解析页面导航建议"""
        if not any(keyword in response_text for keyword in _NAVIGATION_KEYWORDS):
            return None

        for words, path, name in _NAVIGATION_ROUTES:
            if any(word in response_text for word in words):
                return {"type": "navigate", "path": path, "name": name}
        return None

    async def get_session(self, session_id: str) -> ChatSessionOutSchema:
        crud = ChatSessionCRUD(self.auth)
        session = await crud.get_by_id(session_id=session_id)
        if not session:
            raise CustomException(msg="会话不存在", code=RET.NOT_FOUND.code)
        return ChatSessionOutSchema.model_validate(_format_session_data(session))

    async def create(self, data: ChatSessionCreateSchema) -> ChatSessionOutSchema:
        crud = ChatSessionCRUD(self.auth)
        session = await crud.create(data=data)
        return ChatSessionOutSchema.model_validate(_format_session_data(session))

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: ChatSessionQueryParam,
        order_by: list[dict[str, str]] | None = None,
    ) -> PageResultSchema[ChatSessionOutSchema]:
        crud = ChatSessionCRUD(self.auth)
        rows, total = await crud.list_page(
            page_no=page_no,
            page_size=page_size,
            title=search.title,
            order_by=order_by,
        )
        items = [ChatSessionOutSchema.model_validate(_format_session_data(row, with_messages=False)) for row in rows]
        return PageResultSchema[ChatSessionOutSchema](
            page_no=page_no,
            page_size=page_size,
            total=total,
            has_next=page_no * page_size < total,
            items=items,
        )

    async def update(self, session_id: str, data: ChatSessionUpdateSchema) -> None:
        crud = ChatSessionCRUD(self.auth)
        if not await crud.get_by_id(session_id=session_id):
            raise CustomException(msg="会话不存在", code=RET.NOT_FOUND.code)
        await crud.rename(session_id=session_id, data=data)

    async def delete(self, session_ids: list[str]) -> None:
        if not session_ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        crud = ChatSessionCRUD(self.auth)
        existing = await crud.get_existing_ids(session_ids)
        for session_id in session_ids:
            if session_id not in existing:
                raise CustomException(msg=f"会话不存在: {session_id}", code=RET.NOT_FOUND.code)
        await crud.delete(session_ids=session_ids)


# ================================================= #
# ******************* AI 模型配置 ****************** #
# ================================================= #


_AI_MODEL_TTL = 604800  # AI 模型配置缓存 7 天，不活跃用户自动清理
_AI_MODEL_LOCK_TTL = 10  # 读改写锁最长持有时间(秒)


@asynccontextmanager
async def _model_config_lock(redis: Redis, user_id: int) -> AsyncGenerator[None, None]:
    """用户模型配置读改写的分布式锁：配置以 JSON list 整体存取，并发写会互相覆盖。"""
    crud = RedisCURD(redis)
    key = f"{RedisInitKeyConfig.AI_MODEL_CONFIG.key}:lock:{user_id}"
    acquired, token = await crud.lock(key=key, expire=_AI_MODEL_LOCK_TTL)
    if not acquired:
        raise CustomException(msg="模型配置正在被修改，请稍后重试")
    try:
        yield
    finally:
        await crud.unlock(key=key, value=token)


def _ai_model_items_key(user_id: int) -> str:
    return f"{RedisInitKeyConfig.AI_MODEL_CONFIG.key}:items:{user_id}"


def _ai_model_active_key(user_id: int) -> str:
    return f"{RedisInitKeyConfig.AI_MODEL_CONFIG.key}:active:{user_id}"


# 配置项中需要静态加密的敏感字段：Redis 中的 api_key 一律以密文存储
_SECRET_FIELD = "api_key"


def _seal_item(item: dict[str, Any]) -> dict[str, Any]:
    """落盘前加密 api_key，其余字段保持明文（用于展示与检索）。"""
    sealed = dict(item)
    if sealed.get(_SECRET_FIELD):
        sealed[_SECRET_FIELD] = CryptoUtil.encrypt(sealed[_SECRET_FIELD])
    return sealed


def _open_item(item: dict[str, Any]) -> dict[str, Any]:
    """读取后解密 api_key；加密能力上线前的历史明文原样返回。"""
    opened = dict(item)
    if opened.get(_SECRET_FIELD):
        opened[_SECRET_FIELD] = CryptoUtil.decrypt_or_keep(opened[_SECRET_FIELD])
    return opened


async def get_user_model_config(redis: Redis, user_id: int) -> dict[str, Any] | None:
    """读取当前激活的 AI 模型配置；不存在或未激活返回 None。"""
    active_id = await RedisCURD(redis).get(_ai_model_active_key(user_id))
    if not active_id:
        return None
    items = await list_user_model_configs(redis, user_id)
    for item in items:
        if item.get("id") == active_id:
            return item
    return None


async def _read_raw_items(redis: Redis, user_id: int) -> list[dict[str, Any]]:
    """读取存储层的原始配置项（api_key 为密文）。"""
    raw = await RedisCURD(redis).get(_ai_model_items_key(user_id))
    if not raw:
        return []
    try:
        data = json.loads(raw)
        if isinstance(data, list):
            # 读路径续期：活跃用户即使长期不改配置，也不能让配置和加密 key 到期丢失
            try:
                await RedisCURD(redis).expire(_ai_model_items_key(user_id), _AI_MODEL_TTL)
            except Exception as e:
                logger.warning(f"AI 模型配置续期失败: {e}")
            return data
        return []
    except (json.JSONDecodeError, TypeError):
        logger.warning("AI 模型配置列表 JSON 解析失败: user_id={}", user_id)
        return []


async def _write_raw_items(redis: Redis, user_id: int, items: list[dict[str, Any]]) -> None:
    """写入配置项：加密敏感字段后整体落盘（调用方需持有读改写锁）。"""
    await RedisCURD(redis).set(
        _ai_model_items_key(user_id),
        json.dumps([_seal_item(it) for it in items], ensure_ascii=False),
        expire=_AI_MODEL_TTL,
    )


async def list_user_model_configs(redis: Redis, user_id: int) -> list[dict[str, Any]]:
    """列出用户的所有模型配置项（api_key 已解密为明文）。"""
    return [_open_item(it) for it in await _read_raw_items(redis, user_id)]


async def get_active_model_id(redis: Redis, user_id: int) -> str | None:
    """读取当前激活的模型配置 ID；为空表示使用系统默认。"""
    key = _ai_model_active_key(user_id)
    value = await RedisCURD(redis).get(key)
    if value:
        try:
            await RedisCURD(redis).expire(key, _AI_MODEL_TTL)
        except Exception as e:
            logger.warning(f"AI 活跃模型续期失败: {e}")
    return value


async def purge_user_model_configs(redis: Redis, user_id: int) -> None:
    """删除用户时清理其 AI 模型配置与相关键。"""
    crud = RedisCURD(redis)
    await crud.delete(_ai_model_items_key(user_id))
    await crud.delete(_ai_model_active_key(user_id))
    await crud.delete(f"{RedisInitKeyConfig.AI_MODEL_CONFIG.key}:lock:{user_id}")


async def create_user_model_config(
    redis: Redis,
    user_id: int,
    config: AiModelConfigSchema,
) -> dict[str, Any]:
    """新增一个模型配置项。"""
    await validate_outbound_url_async(config.base_url)
    async with _model_config_lock(redis, user_id):
        items = await list_user_model_configs(redis, user_id)
        item = {
            **config.model_dump(),
            "id": uuid.uuid4().hex,
            "created_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
        items.append(item)
        await _write_raw_items(redis, user_id, items)

        # 若用户尚未激活任何配置，自动激活新增的
        if not await get_active_model_id(redis, user_id):
            await RedisCURD(redis).set(_ai_model_active_key(user_id), item["id"], expire=_AI_MODEL_TTL)

    logger.info("已新增 AI 模型配置: user_id={} name={} id={}", user_id, config.name, item["id"])
    return item


async def update_user_model_config(
    redis: Redis,
    user_id: int,
    config_id: str,
    config: AiModelConfigSchema | AiModelConfigUpdateSchema,
) -> dict[str, Any] | None:
    """更新指定 ID 的模型配置项；不存在返回 None。"""
    await validate_outbound_url_async(config.base_url)
    async with _model_config_lock(redis, user_id):
        items = await list_user_model_configs(redis, user_id)
        target = next((it for it in items if it.get("id") == config_id), None)
        if not target:
            return None
        payload = config.model_dump()
        api_key = payload.pop("api_key", None)
        if api_key:
            target["api_key"] = api_key
        target.update(payload)
        await _write_raw_items(redis, user_id, items)
    logger.info("已更新 AI 模型配置: user_id={} id={}", user_id, config_id)
    return target


async def delete_user_model_config(redis: Redis, user_id: int, config_id: str) -> bool:
    """删除指定 ID 的模型配置项；若该 ID 是当前激活则清空激活。"""
    async with _model_config_lock(redis, user_id):
        items = await list_user_model_configs(redis, user_id)
        new_items = [it for it in items if it.get("id") != config_id]
        if len(new_items) == len(items):
            return False
        await _write_raw_items(redis, user_id, new_items)
        active_id = await get_active_model_id(redis, user_id)
        if active_id == config_id:
            await RedisCURD(redis).delete(_ai_model_active_key(user_id))
    logger.info("已删除 AI 模型配置: user_id={} id={}", user_id, config_id)
    return True


async def set_active_model_config(redis: Redis, user_id: int, config_id: str) -> bool:
    """设置当前激活的模型配置项；id 为空字符串或 "__default__" 表示使用系统默认。"""
    if config_id in ("", "__default__"):
        await RedisCURD(redis).delete(_ai_model_active_key(user_id))
        logger.info("已切换到系统默认模型: user_id={}", user_id)
        return True
    items = await list_user_model_configs(redis, user_id)
    if not any(it.get("id") == config_id for it in items):
        return False
    await RedisCURD(redis).set(_ai_model_active_key(user_id), config_id, expire=_AI_MODEL_TTL)
    logger.info("已切换 AI 模型: user_id={} id={}", user_id, config_id)
    return True


class AiModelConfigService:
    """AI 模型配置业务服务（多配置 + 激活切换）"""

    def __init__(self, auth: AuthSchema, redis: Redis) -> None:
        self.auth = auth
        self.redis = redis

    @property
    def _user_id(self) -> int:
        return self.auth.user.id

    @staticmethod
    def _public_item(item: dict[str, Any]) -> dict[str, Any]:
        """API 输出不携带明文密钥，只暴露是否已保存。"""
        public = {key: value for key, value in item.items() if key != "api_key"}
        public["has_api_key"] = bool(str(item.get("api_key") or "").strip())
        return public

    async def list_configs(self) -> dict[str, Any]:
        """获取配置列表 + 当前激活 ID。"""
        items = await list_user_model_configs(self.redis, self._user_id)
        active_id = await get_active_model_id(self.redis, self._user_id)
        return {"items": [self._public_item(item) for item in items], "active_id": active_id}

    async def get_active(self) -> dict[str, Any] | None:
        return await get_user_model_config(self.redis, self._user_id)

    async def readiness(self) -> AiReadinessSchema:
        """按模型工厂的优先级检查配置，不构建客户端或加载向量模型。"""
        config = await self.get_active() or {}
        chat = (
            config.get("api_key") or settings.OPENAI_API_KEY,
            config.get("base_url") or settings.OPENAI_BASE_URL,
            config.get("model_id") or settings.OPENAI_MODEL,
        )
        knowledge = (settings.VECTOR_DATABASE_URL, settings.VECTOR_TABLE_NAME, settings.FASTEMBED_MODEL)
        return AiReadinessSchema(
            chat="configured" if all(value.strip() for value in chat) else "missing",
            knowledge="configured" if all(value.strip() for value in knowledge) and settings.FASTEMBED_DIMENSIONS > 0 else "missing",
            mcp=await self._mcp_readiness(),
        )

    async def _mcp_readiness(self) -> ReadinessStatus:
        if not self.auth.user.is_superuser and "module_task:ai:mcp:query" not in (self.auth.permissions or []):
            return "unknown"
        from app.core.database import async_db_session
        from app.modules.ai.management.service import AiMcpQueryParam, AiMcpService

        try:
            async with async_db_session() as db:
                page = await AiMcpService(self.auth, db).page(1, 1, AiMcpQueryParam(status=0))
                if not page.items:
                    return "missing"
                return "configured" if page.items[0].status == 0 else "unknown"
        except Exception:  # noqa: BLE001 - 可选服务配置不可读不影响对话，不向用户返回异常内容
            logger.warning("无法读取 MCP 本地配置状态")
            return "unknown"

    async def create(self, config: AiModelConfigSchema) -> dict[str, Any]:
        item = await create_user_model_config(self.redis, self._user_id, config)
        return self._public_item(item)

    async def update(
        self, config_id: str, config: AiModelConfigSchema | AiModelConfigUpdateSchema
    ) -> dict[str, Any]:
        result = await update_user_model_config(self.redis, self._user_id, config_id, config)
        if result is None:
            raise CustomException(msg="模型配置不存在", code=RET.NOT_FOUND.code)
        return self._public_item(result)

    async def delete(self, config_id: str) -> None:
        ok = await delete_user_model_config(self.redis, self._user_id, config_id)
        if not ok:
            raise CustomException(msg="模型配置不存在", code=RET.NOT_FOUND.code)

    async def set_active(self, config_id: str) -> None:
        ok = await set_active_model_config(self.redis, self._user_id, config_id)
        if not ok:
            raise CustomException(msg="模型配置不存在", code=RET.NOT_FOUND.code)


# ── OpenAI 兼容接口探测：拉取模型列表 / 连通性测试（不落库）───────────────
# 只用于「按填写中的接口与密钥」做即时探测，配置落库仍走上面的 AiModelConfigService。
# 安全：base_url 已由 schema 校验为 http(s)；仅取结果的模型 id / owned_by，不回显密钥。

_AI_PROBE_TIMEOUT = 20.0


async def resolve_probe_api_key(
    redis: Redis,
    user_id: int,
    *,
    api_key: str | None,
    config_id: str | None,
) -> str:
    """解析探测用的 API Key：显式填写优先，否则只允许复用当前用户自己的配置。"""
    supplied = str(api_key or "").strip()
    if supplied:
        return supplied
    if not config_id:
        raise CustomException(msg="API Key 不能为空")
    for item in await list_user_model_configs(redis, user_id):
        if item.get("id") == config_id:
            stored = str(item.get("api_key") or "").strip()
            if not stored:
                raise CustomException(msg="该模型配置未保存 API Key")
            return stored
    raise CustomException(msg="模型配置不存在", code=RET.NOT_FOUND.code)


def _ai_auth_headers(api_key: str) -> dict[str, str]:
    """构造 Bearer 鉴权头（密钥只放进请求头，不落日志）。"""
    return {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}


async def probe_available_models(base_url: str, api_key: str) -> list[dict[str, Any]]:
    """拉取接口可用的模型列表（GET {base_url}/models）。

    返回:
    - list[dict[str, Any]]: [{id, owned_by}]

    异常:
    - CustomException: 接口不可达或返回非 2xx
    """
    url = f"{base_url.rstrip('/')}/models"
    try:
        await validate_outbound_url_async(url)
    except ValueError as e:
        raise CustomException(msg=f"请求模型列表失败: {e}") from e
    try:
        async with httpx.AsyncClient(timeout=_AI_PROBE_TIMEOUT, follow_redirects=False) as client:
            response = await client.get(url, headers=_ai_auth_headers(api_key))
    except httpx.HTTPError as e:
        raise CustomException(msg=f"请求模型列表失败: {type(e).__name__}") from e
    if response.status_code >= 400:
        raise CustomException(msg=f"请求模型列表失败: HTTP {response.status_code}")
    payload: dict[str, Any] = response.json() or {}
    items = payload.get("data") or []
    return [
        {"id": str(item.get("id")), "owned_by": item.get("owned_by")}
        for item in items
        if isinstance(item, dict) and item.get("id")
    ]


async def probe_model_connection(base_url: str, api_key: str, model_id: str) -> dict[str, Any]:
    """连通性测试：发一次最小 chat/completions 请求（max_tokens=1）。

    返回:
    - dict[str, Any]: {ok, model_id, latency_ms}

    异常:
    - CustomException: 接口不可达或返回非 2xx
    """
    url = f"{base_url.rstrip('/')}/chat/completions"
    body = {"model": model_id, "messages": [{"role": "user", "content": "ping"}], "max_tokens": 1}
    started = time.perf_counter()
    try:
        await validate_outbound_url_async(url)
    except ValueError as e:
        raise CustomException(msg=f"连通性测试失败: {e}") from e
    try:
        async with httpx.AsyncClient(timeout=_AI_PROBE_TIMEOUT, follow_redirects=False) as client:
            response = await client.post(url, headers=_ai_auth_headers(api_key), json=body)
    except httpx.HTTPError as e:
        raise CustomException(msg=f"连通性测试失败: {type(e).__name__}") from e
    latency_ms = int((time.perf_counter() - started) * 1000)
    if response.status_code >= 400:
        raise CustomException(msg=f"连通性测试失败: HTTP {response.status_code}")
    return {"ok": True, "model_id": model_id, "latency_ms": latency_ms}
