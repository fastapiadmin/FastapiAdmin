"""AI 只读工具注册表（FastHub ``ai_tools`` 的只读子集）。

设计要点：
- **只读**：服务器状态、定时任务、Redis 键名；不提供写入/删除/执行命令类工具
  （FastHub 的 ``run_host_command`` / 本机终端在多租户 Web 下等于 RCE，明确不移植）；
- **工具签名只允许模型可填的参数**：``auth`` / ``redis`` 通过闭包捕获，绝不放进函数签名，
  否则会被当成「需要模型提供的参数」而诱发无效调用；
- 工具内部异常**不抛给模型**，统一转成 ``{"error": ...}``，避免一次工具失败中断整轮对话；
- 需要数据库的工具自行开短生命周期 session（与传输引擎一致），不依赖请求级 session。
"""

import inspect
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from app.core.base_schema import AuthSchema
from app.core.database import async_db_session
from app.core.logger import logger
from app.modules.monitor.cache.browser import RedisBrowserService
from app.modules.monitor.online.service import OnlineService
from app.modules.monitor.server.service import ServerService
from app.modules.system.dept.schema import DeptQueryParam
from app.modules.system.dept.service import DeptService
from app.modules.system.dict.schema import DictTypeQueryParam
from app.modules.system.dict.service import DictTypeService
from app.modules.system.menu.schema import MenuQueryParam
from app.modules.system.menu.service import MenuService
from app.modules.system.notice.schema import NoticeQueryParam
from app.modules.system.notice.service import NoticeService
from app.modules.system.role.schema import RoleQueryParam
from app.modules.system.role.service import RoleService
from app.modules.system.ticket.schema import TicketQueryParam
from app.modules.system.ticket.service import TicketService
from app.modules.system.user.schema import UserQueryParam
from app.modules.system.user.service import UserService
from app.modules.task.cronjob.job.model import JobModel
from app.modules.task.cronjob.job.schema import JobQueryParam
from app.modules.task.cronjob.job.service import JobService
from app.modules.task.orchestration.schema import OrchestrationQueryParam
from app.modules.task.orchestration.service import OrchestrationService

# 单次返回的条目上限（防止把大结果塞进上下文）
_MAX_ENTRIES = 200
_MAX_JOBS = 50
_MAX_KEYS = 200
_MAX_LIST_ROWS = 30
_MAX_MENU_ROWS = 40
_MAX_ONLINE_ROWS = 20
_MAX_JOB_LOG_ROWS = 20

_TICKET_STATUS = {0: "待处理", 1: "处理中", 2: "已完成", 3: "已关闭"}
_TICKET_TYPE = {"bug": "缺陷", "suggestion": "建议", "optimize": "优化", "other": "其他"}
_WORKFLOW_STATUS = {0: "启用", 1: "停用"}
_NOTICE_STATUS = {0: "草稿", 1: "已发布", 2: "已归档"}
_NOTICE_TYPE = {"1": "通知", "2": "公告"}
_JOB_STATUS = {0: "待执行", 1: "执行中", 2: "成功", 3: "失败", 4: "超时", 5: "已取消"}
_COMMON_STATUS = {0: "正常", 1: "停用"}
_MENU_TYPE = {1: "目录", 2: "菜单", 3: "按钮", 4: "外链"}
_DATA_SCOPE = {1: "仅本人", 2: "本部门及以下", 3: "全部数据", 4: "自定义部门及子部门"}


def _label(mapping: dict, value: object) -> str:
    try:
        return mapping.get(int(value), "未知")  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return "未知"


@dataclass(frozen=True)
class ReadonlyToolSpec:
    """一个只读工具：名字、描述、可调用对象与权限元数据。"""

    name: str
    description: str
    func: Callable[..., Awaitable[Any]]
    permission: str = ""
    risk: str = "read"
    requires_confirmation: bool = False


def _envelope(items: list[dict[str, Any]], total: int, summary: dict[str, Any] | None = None) -> dict[str, Any]:
    """统一列表结果：总数、返回数、是否截断、摘要、明细。"""
    return {
        "total": total,
        "returned": len(items),
        "truncated": total > len(items),
        "summary": summary or {},
        "items": items,
    }


def _error(action: str, exc: BaseException) -> dict[str, Any]:
    logger.warning(f"AI 只读工具[{action}]失败: {type(exc).__name__}: {exc}")
    return {"error": f"{action}失败: {type(exc).__name__}: {exc}"[:300]}


def _has_permission(auth: AuthSchema | None, permission: str) -> bool:
    """工具必须与对应接口使用同一权限，不能只靠聊天权限绕过。"""
    if auth is None:
        return False
    user = getattr(auth, "user", None)
    if getattr(user, "is_superuser", False):
        return True
    return permission in (getattr(auth, "permissions", None) or [])


def build_readonly_tools(auth: AuthSchema, redis: Any | None = None) -> list[ReadonlyToolSpec]:
    """构造当前用户可用的只读工具列表；按接口权限逐项授权。"""

    async def server_status() -> dict[str, Any]:
        """查询服务器资源状态：CPU、内存、磁盘使用率。"""
        try:
            info = await ServerService.get_server_monitor_info()
            return {
                "cpu": info.cpu.model_dump(),
                "memory": info.mem.model_dump(),
                "disks": [disk.model_dump() for disk in (info.disks or [])][:10],
            }
        except Exception as exc:
            return _error("查询服务器状态", exc)

    async def cron_jobs(limit: int = 20) -> list[dict[str, Any]]:
        """列出定时任务（名称、触发方式、下次执行时间、状态）。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_JOBS))
            async with async_db_session() as db:
                rows = (
                    await db.execute(
                        select(JobModel)
                        .where(JobModel.is_deleted.is_(False))
                        .order_by(JobModel.id.desc())
                        .limit(count)
                    )
                ).scalars().all()
            return [
                {
                    "job_name": row.job_name,
                    "trigger_type": row.trigger_type,
                    "next_run_time": row.next_run_time,
                    "status": row.status,
                }
                for row in rows
            ]
        except Exception as exc:
            return [_error("列出定时任务", exc)]

    async def list_users(limit: int = 20) -> list[dict[str, Any]]:
        """列出用户（只返回账号、昵称、状态、部门，不返回手机号/邮箱/密码）。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                page = await UserService(auth, db).page(1, count, UserQueryParam())
            return [
                {
                    "id": item.id,
                    "username": item.username,
                    "name": item.name,
                    "status": item.status,
                    "status_label": _label(_COMMON_STATUS, item.status),
                    "dept_name": item.dept_name,
                    "is_superuser": item.is_superuser,
                }
                for item in page.items
            ]
        except Exception as exc:
            return [_error("列出用户", exc)]

    async def list_roles(limit: int = 20) -> list[dict[str, Any]]:
        """列出角色（名称、编码、状态、数据范围）。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                page = await RoleService(auth, db).page(1, count, RoleQueryParam())
            return [
                {
                    "id": item.id,
                    "name": item.name,
                    "code": item.code,
                    "status": item.status,
                    "status_label": _label(_COMMON_STATUS, item.status),
                    "data_scope": item.data_scope,
                    "data_scope_label": _label(_DATA_SCOPE, item.data_scope),
                }
                for item in page.items
            ]
        except Exception as exc:
            return [_error("列出角色", exc)]

    async def list_tickets(limit: int = 20) -> list[dict[str, Any]]:
        """列出最近工单（标题、类型、状态、摘要）。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                page = await TicketService(auth, db).page(1, count, TicketQueryParam())
            return [
                {
                    "id": item.id,
                    "title": item.title,
                    "ticket_type": str(getattr(item.ticket_type, "value", item.ticket_type)),
                    "ticket_type_label": _TICKET_TYPE.get(str(getattr(item.ticket_type, "value", item.ticket_type)), "未知"),
                    "status": item.status,
                    "status_label": _label(_TICKET_STATUS, item.status),
                    "summary": (item.summary or "")[:120],
                }
                for item in page.items
            ]
        except Exception as exc:
            return [_error("列出工单", exc)]

    async def list_workflows(limit: int = 20) -> list[dict[str, Any]]:
        """列出流程编排（名称、状态、节点数、最近运行状态）。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                page = await OrchestrationService(auth, db).page(1, count, OrchestrationQueryParam())
            return [
                {
                    "id": item.id,
                    "name": item.name,
                    "status": item.status,
                    "status_label": _label(_WORKFLOW_STATUS, item.status),
                    "node_count": item.node_count,
                    "last_run_status": item.last_run_status,
                }
                for item in page.items
            ]
        except Exception as exc:
            return [_error("列出流程编排", exc)]

    async def list_notices(limit: int = 20) -> list[dict[str, Any]]:
        """列出公告（标题、类型、状态、创建时间）。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                page = await NoticeService(auth, db).page(1, count, NoticeQueryParam())
            return [
                {
                    "id": item.id,
                    "title": item.notice_title,
                    "notice_type": item.notice_type,
                    "notice_type_label": _NOTICE_TYPE.get(str(item.notice_type), "未知"),
                    "status": item.status,
                    "status_label": _label(_NOTICE_STATUS, item.status),
                    "created_time": item.created_time,
                }
                for item in page.items
            ]
        except Exception as exc:
            return [_error("列出公告", exc)]

    async def list_departments(limit: int = 50) -> list[dict[str, Any]]:
        """列出部门（名称、编码、父部门、状态），按树展开为平铺列表。"""
        try:
            count = max(1, min(int(limit or 50), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                tree = await DeptService(auth, db).tree(DeptQueryParam())

            flat: list[dict[str, Any]] = []

            def collect(nodes: list[dict[str, Any]]) -> None:
                for node in nodes:
                    flat.append(
                        {
                            "id": node.get("id"),
                            "name": node.get("name"),
                            "code": node.get("code"),
                            "parent_id": node.get("parent_id"),
                            "status": node.get("status"),
                            "status_label": _label(_COMMON_STATUS, node.get("status")),
                        }
                    )
                    collect(node.get("children") or [])

            collect(tree)
            return flat[:count]
        except Exception as exc:
            return [_error("列出部门", exc)]

    async def list_menus(limit: int = 80) -> list[dict[str, Any]]:
        """列出菜单树（标题、权限标识、类型、父菜单、状态），平铺返回。"""
        try:
            count = max(1, min(int(limit or 40), _MAX_MENU_ROWS))
            async with async_db_session() as db:
                tree = await MenuService(auth, db).tree(MenuQueryParam())
            flat: list[dict[str, Any]] = []

            def collect(nodes: list[dict[str, Any]]) -> None:
                for node in nodes:
                    flat.append(
                        {
                            "id": node.get("id"),
                            "title": node.get("title") or node.get("name"),
                            "permission": node.get("permission"),
                            "type": node.get("type"),
                            "type_label": _label(_MENU_TYPE, node.get("type")),
                            "parent_id": node.get("parent_id"),
                            "status": node.get("status"),
                            "status_label": _label(_COMMON_STATUS, node.get("status")),
                        }
                    )
                    collect(node.get("children") or [])

            collect(tree)
            type_counts: dict[str, int] = {}
            for item in flat:
                type_counts[item["type_label"]] = type_counts.get(item["type_label"], 0) + 1
            return _envelope(flat[:count], len(flat), {"by_type": type_counts})
        except Exception as exc:
            return _error("列出菜单", exc)

    async def list_dict_types(limit: int = 30) -> list[dict[str, Any]]:
        """列出字典类型（名称、编码、状态）。"""
        try:
            count = max(1, min(int(limit or 30), _MAX_LIST_ROWS))
            async with async_db_session() as db:
                page = await DictTypeService(auth, db).page(1, count, DictTypeQueryParam())
            return [
                {
                    "id": item.id,
                    "dict_name": item.dict_name,
                    "dict_type": item.dict_type,
                    "status": item.status,
                    "status_label": _label(_COMMON_STATUS, item.status),
                }
                for item in page.items
            ]
        except Exception as exc:
            return [_error("列出字典类型", exc)]

    async def list_job_logs(limit: int = 20) -> list[dict[str, Any]]:
        """列出最近的定时任务执行日志。"""
        try:
            count = max(1, min(int(limit or 20), _MAX_JOB_LOG_ROWS))
            async with async_db_session() as db:
                page = await JobService(auth, db).get_job_log_page(1, count, JobQueryParam())
            items = [
                {
                    "job_id": item.job_id,
                    "job_name": item.job_name,
                    "trigger_type": item.trigger_type,
                    "status": item.status,
                    "status_label": _label(_JOB_STATUS, item.status),
                    "error": (item.error or "")[:120],
                }
                for item in page.items
            ]
            by_status: dict[str, int] = {}
            for item in items:
                by_status[item["status_label"]] = by_status.get(item["status_label"], 0) + 1
            return _envelope(items, page.total, {"by_status": by_status})
        except Exception as exc:
            return _error("列出任务执行日志", exc)

    async def list_online_users(limit: int = 30) -> list[dict[str, Any]]:
        """列出在线会话（用户名、昵称、登录 IP/时间），不含手机号和邮箱。"""
        if redis is None:
            return [{"error": "Redis 不可用"}]
        try:
            count = max(1, min(int(limit or 20), _MAX_ONLINE_ROWS))
            async with async_db_session() as db:
                rows = await OnlineService.get_online_list(redis, db=db)
            items = [
                {
                    "user_name": item.get("user_name"),
                    "name": item.get("name"),
                    "ipaddr": item.get("ipaddr"),
                    "login_time": item.get("login_time"),
                    "browser": item.get("browser"),
                }
                for item in rows[:count]
            ]
            users = {item.get("user_name") for item in rows if item.get("user_name")}
            return _envelope(items, len(rows), {"unique_users": len(users)})
        except Exception as exc:
            return _error("列出在线用户", exc)

    async def search_knowledge_docs(query: str, limit: int = 5) -> dict[str, Any]:
        """检索知识库文档，返回标题、内容片段和来源。"""
        try:
            from app.modules.task.ai.knowledge.service import search_knowledge

            return await search_knowledge(query, limit, auth)
        except Exception as exc:
            return _error("检索知识库", exc)

    async def redis_keys(pattern: str = "*", limit: int = 50) -> dict[str, Any]:
        """按模式浏览 Redis 键名（只返回键名，不读取值）。"""
        if redis is None:
            return {"error": "Redis 不可用"}
        try:
            count = max(1, min(int(limit or 50), _MAX_KEYS))
            page = await RedisBrowserService.scan_keys(redis, db=0, pattern=pattern or "*", count=count)
            return {"keys": [item.key for item in page.keys][:count], "cursor": page.cursor}
        except Exception as exc:
            return _error("浏览 Redis 键", exc)

    tools: list[ReadonlyToolSpec] = []
    if _has_permission(auth, "module_monitor:server:query"):
        tools.append(
            ReadonlyToolSpec(
                "server_status",
                "查询服务器 CPU/内存/磁盘使用率",
                server_status,
                permission="module_monitor:server:query",
            )
        )
    if _has_permission(auth, "module_task:cronjob:job:query"):
        tools.append(
            ReadonlyToolSpec(
                "cron_jobs",
                "列出最近的定时任务及其状态",
                cron_jobs,
                permission="module_task:cronjob:job:query",
            )
        )
    if _has_permission(auth, "module_system:user:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_users",
                "列出用户账号、昵称、状态和部门（脱敏，不含手机号/邮箱）",
                list_users,
                permission="module_system:user:query",
            )
        )
    if _has_permission(auth, "module_system:role:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_roles",
                "列出角色名称、编码、状态和数据范围",
                list_roles,
                permission="module_system:role:query",
            )
        )
    if _has_permission(auth, "module_task:ai:chat:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_tickets",
                "列出最近的工单及其类型、状态、摘要",
                list_tickets,
                permission="module_task:ai:chat:query",
            )
        )
    if _has_permission(auth, "module_task:workflow:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_workflows",
                "列出流程编排及其状态、节点数和最近运行状态",
                list_workflows,
                permission="module_task:workflow:query",
            )
        )
    if _has_permission(auth, "module_system:notice:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_notices",
                "列出公告标题、类型、状态和创建时间",
                list_notices,
                permission="module_system:notice:query",
            )
        )
    if _has_permission(auth, "module_system:dept:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_departments",
                "列出部门名称、编码、父部门和状态",
                list_departments,
                permission="module_system:dept:query",
            )
        )
    if _has_permission(auth, "module_system:menu:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_menus",
                "汇总菜单类型/状态并返回部分菜单明细",
                list_menus,
                permission="module_system:menu:query",
            )
        )
    if _has_permission(auth, "module_system:dict_type:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_dict_types",
                "列出字典类型名称、编码和状态",
                list_dict_types,
                permission="module_system:dict_type:query",
            )
        )
    if _has_permission(auth, "module_task:cronjob:job:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_job_logs",
                "汇总最近任务执行状态并返回部分日志",
                list_job_logs,
                permission="module_task:cronjob:job:query",
            )
        )
    if _has_permission(auth, "module_monitor:online:query"):
        tools.append(
            ReadonlyToolSpec(
                "list_online_users",
                "汇总在线会话数和用户数并返回部分会话",
                list_online_users,
                permission="module_monitor:online:query",
            )
        )
    if _has_permission(auth, "module_task:ai:chat:query"):
        tools.append(
            ReadonlyToolSpec(
                "search_knowledge",
                "检索知识库中的操作手册、故障处理和业务文档",
                search_knowledge_docs,
                permission="module_task:ai:chat:query",
            )
        )
    if _has_permission(auth, "module_monitor:cache:query"):
        tools.append(
            ReadonlyToolSpec(
                "redis_keys",
                "按模式浏览 Redis 键名（只读，不读取值）",
                redis_keys,
                permission="module_monitor:cache:query",
            )
        )
    _assert_no_injected_params(tools)
    return tools


def _assert_no_injected_params(tools: list[ReadonlyToolSpec]) -> None:
    """守卫：工具签名里不允许出现由闭包捕获的参数（否则模型会试图传它们）。"""
    forbidden = {"auth", "self", "cls", "redis", "db"}
    for spec in tools:
        params = set(inspect.signature(spec.func).parameters)
        leaked = params & forbidden
        if leaked:
            raise RuntimeError(f"AI 工具 {spec.name} 的签名包含闭包参数: {sorted(leaked)}")
