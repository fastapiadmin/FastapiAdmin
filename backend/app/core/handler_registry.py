"""内置 handler 注册与解析。

与调度器无关：DBOS workflow/step 和脚本都只通过这里解析 ``builtin:<handler>``。
只接受 handlers 包内显式声明的可调用对象，绝不回退到 exec。
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
from collections.abc import Callable
from typing import Any

from app.config.setting import settings
from app.core.logger import logger

BUILTIN_PREFIX = "builtin:"
BUILTIN_HANDLERS_MODULE = "app.modules.task.cronjob.node.handlers"
_BUILTIN_NAME_RE = re.compile(r"^[a-z_][a-z0-9_]*(\.[a-z_][a-z0-9_]*)?$")
_BUILTIN_ALIASES = {"ai.workflow.run": "ai_workflow.run"}
_HANDLERS: dict[str, Callable[..., Any]] = {}


def register_handler(name: str, handler: Callable[..., Any]) -> None:
    _HANDLERS[name] = handler


def resolve_handler(code_block: str | None) -> Callable[..., Any] | None:
    raw = (code_block or "").strip()
    if not raw.startswith(BUILTIN_PREFIX):
        return None
    name = raw[len(BUILTIN_PREFIX) :].strip()
    name = _BUILTIN_ALIASES.get(name, name)
    if not _BUILTIN_NAME_RE.match(name):
        raise ValueError(f"内置处理器名称非法（仅允许 模块名[.函数名]，实际 {raw!r}）")

    cached = _HANDLERS.get(name)
    if cached is not None:
        return cached

    module_name, _, func_name = name.partition(".")
    func_name = func_name or module_name
    module_path = f"{BUILTIN_HANDLERS_MODULE}.{module_name}"
    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError as exc:
        raise ValueError(f"内置处理器模块不存在：{module_path}") from exc
    handler = getattr(module, func_name, None)
    if handler is None or not callable(handler):
        raise ValueError(f"内置处理器不可用（{module_path}.{func_name} 不存在或不可调用）")

    declared = getattr(module, "HANDLERS", None)
    if isinstance(declared, dict):
        if declared.get(func_name) is not handler:
            raise ValueError(f"内置处理器未在该模块的 HANDLERS 中声明：{module_path}.{func_name}")
    elif getattr(handler, "__module__", None) != module.__name__:
        raise ValueError(
            f"内置处理器必须在本模块内定义或经 HANDLERS 声明：{module_path}.{func_name} "
            f"实际来自 {getattr(handler, '__module__', '未知来源')}，已拒绝"
        )
    _HANDLERS[name] = handler
    return handler


def describe_schedulability(code_block: str | None) -> tuple[bool, str | None]:
    raw = (code_block or "").strip()
    if not raw:
        return False, "未配置函数或代码块（节点不会执行）"
    if raw.startswith(BUILTIN_PREFIX):
        try:
            resolve_handler(raw)
        except ValueError as exc:
            return False, f"内置处理器不可用：{exc}"
        return True, None
    if not settings.SCHEDULER_ALLOW_CODE_EXEC:
        return False, (
            "服务端已禁用代码块执行（SCHEDULER_ALLOW_CODE_EXEC=False）；"
            "请改用内置函数型任务——把 func 改为 builtin:<模块名>[.<函数名>]（不经 exec，不受该开关限制）"
        )
    return True, None


def require_schedulable(code_block: str | None) -> None:
    from app.core.exceptions import CustomException

    ok, reason = describe_schedulability(code_block)
    if not ok:
        raise CustomException(msg=reason or "当前任务不可调度，请检查任务配置")


def list_handlers(*, include_async: bool = False, include_scheduled: bool = True) -> dict[str, Any]:
    package = importlib.import_module(BUILTIN_HANDLERS_MODULE)
    items: list[dict[str, Any]] = []
    for module_info in pkgutil.iter_modules(package.__path__):
        if module_info.name.startswith("_") or module_info.name == "base":
            continue
        module = importlib.import_module(f"{BUILTIN_HANDLERS_MODULE}.{module_info.name}")
        for spec in getattr(module, "HANDLER_SPECS", ()) or ():
            try:
                handler = resolve_handler(f"{BUILTIN_PREFIX}{spec.key}")
            except ValueError:
                continue
            if handler is None:
                continue
            if inspect.iscoroutinefunction(handler) and not include_async:
                continue
            if spec.key in {"ai_team_scheduled.run", "ai_workflow_scheduled.run"} and not include_scheduled:
                continue
            items.append(
                {
                    "key": spec.key,
                    "label": spec.label,
                    "description": spec.description,
                    "params": [
                        {
                            "name": param.name,
                            "label": param.label,
                            "type": param.type,
                            "required": param.required,
                            "default": param.default,
                            "description": param.description,
                            "minimum": param.minimum,
                            "maximum": param.maximum,
                        }
                        for param in spec.params
                    ],
                }
            )
    items.sort(key=lambda item: (item["label"], item["key"]))
    logger.debug("内置 handler 数量: {}", len(items))
    return {"code_exec_enabled": bool(settings.SCHEDULER_ALLOW_CODE_EXEC), "items": items}
