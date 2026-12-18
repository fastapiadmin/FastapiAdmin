"""模块边界架构守卫：controller 跨 feature 只走 service，service 不得反向依赖 controller。

仓库是 feature-first 结构，一个 feature 就是 ``app/modules/<domain>/<feature>`` 目录
（例如 ``task/ai/chat``、``system/user``）。本文件用 AST 静态扫描 ``controller.py`` /
``*_router.py`` 与 ``service.py`` / ``*_service.py``：

1. controller 跨 feature 的 import 只允许指向对方的 ``service`` 模块，不得直接 import
   别的模块的 ``model`` / ``crud``（存量债务登记在 LEGACY_CROSS_FEATURE_IMPORTS）。
2. service 层不得 import controller / router，防止出现分层倒置与循环依赖。
3. 例外表带理由，且例外失效（import 已被清理）时反向失败，提示删除过期条目。
"""

from __future__ import annotations

import ast
from collections.abc import Iterator
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
MODULES = BACKEND / "app" / "modules"

# 存量跨模块依赖：controller / router -> 对方非 service 模块。
# 新增跨模块依赖必须先下沉到对方 service；这些是历史债务，清理一条删一条。
LEGACY_CROSS_FEATURE_IMPORTS: dict[tuple[str, str], str] = {
    (
        "app/modules/system/auth/controller.py",
        "app.modules.system.user.crud",
    ): "手机验证码登录按手机号查用户（controller 内一次只读查询）；后续应下沉 UserService",
    (
        "app/modules/task/ai/chat/ops_router.py",
        "app.modules.system.log.schema",
    ): "AI 工具审计复用操作日志查询参数 OperationLogQueryParam（纯 schema 类型）",
    (
        "app/modules/task/ai/chat/ops_router.py",
        "app.modules.task.ai.management.model",
    ): "待审批聚合直接只读查询 paused 的 AiWorkflowRun；后续应改走 AiWorkflowService",
    (
        "app/modules/task/ai/chat/ops_router.py",
        "app.modules.task.ai.ops.followup",
    ): "HITL 待确认列表的 ops 函数模块（list_pending_followups 等）",
    (
        "app/modules/task/ai/chat/ops_router.py",
        "app.modules.task.ai.ops.workflow",
    ): "运维 digest / followup 的 ops 入口函数模块",
    (
        "app/modules/task/ai/chat/ops_router.py",
        "app.modules.task.ai.tools.registry",
    ): "只读 AI 工具清单（build_readonly_tools），供 /tools 列表接口使用",
    (
        "app/modules/task/ai/chat/ops_router.py",
        "app.modules.task.ai.tools.write_tools",
    ): "待确认写操作队列（list_pending_tools / confirm_tool）",
    (
        "app/modules/task/ai/management/controller.py",
        "app.modules.system.dept.model",
    ): "部门选项树一次只读查询（组装 label 路径）；后续应改走 DeptService 选项接口",
    (
        "app/modules/task/ai/management/controller.py",
        "app.modules.task.ai.tools.registry",
    ): "查询可用只读工具的清单（build_readonly_tools）",
    (
        "app/modules/task/orchestration/controller.py",
        "app.modules.task.cronjob.node.schema",
    ): "编排节点复用 cronjob 节点 schema 类型（纯 schema）",
}


def _controller_files() -> list[Path]:
    return sorted(path for path in MODULES.rglob("*.py") if path.name == "controller.py" or path.name.endswith("_router.py"))


def _service_files() -> list[Path]:
    return sorted(path for path in MODULES.rglob("*.py") if path.name == "service.py" or path.name.endswith("_service.py"))


def _feature(path: Path) -> str:
    """feature = 文件所在目录相对 app/modules 的路径，例如 task/ai/chat。"""
    return "/".join(path.relative_to(MODULES).with_suffix("").parts[:-1])


def _resolve_import_from(path: Path, node: ast.ImportFrom) -> str | None:
    """把 ``from ... import ...`` 解析成绝对模块路径（支持相对 import）。"""
    if node.level == 0:
        return node.module
    base = path.parent
    for _ in range(node.level - 1):
        base = base.parent
    try:
        parts = list(base.relative_to(BACKEND).parts)
    except ValueError:
        return None
    if node.module:
        parts.extend(node.module.split("."))
    return ".".join(parts)


def _module_imports(path: Path) -> Iterator[tuple[int, str]]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            module = _resolve_import_from(path, node)
            if module:
                yield node.lineno, module
        elif isinstance(node, ast.Import):
            for alias in node.names:
                yield node.lineno, alias.name


def _cross_feature_controller_imports() -> set[tuple[str, str]]:
    """controller 跨 feature 且目标不是对方 service 的 import（source, module）。"""
    pairs: set[tuple[str, str]] = set()
    for path in _controller_files():
        source = path.relative_to(BACKEND).as_posix()
        own_feature = _feature(path)
        for _lineno, module in _module_imports(path):
            if not module.startswith("app.modules."):
                continue
            parts = module.split(".")[2:]
            target_feature = "/".join(parts[:-1])
            if target_feature == own_feature:
                continue
            if _is_service_module(module):
                continue  # 跨模块依赖的唯一合法形态：走对方 service
            pairs.add((source, module))
    return pairs


def _is_service_module(module: str) -> bool:
    leaf = module.split(".")[-1]
    return leaf == "service" or leaf.endswith("_service")


def _is_controller_module(module: str) -> bool:
    leaf = module.split(".")[-1]
    return leaf == "controller" or leaf.endswith("_router")


def test_controller_cross_feature_imports_are_service_or_known_legacy() -> None:
    actual = _cross_feature_controller_imports()
    allowed = set(LEGACY_CROSS_FEATURE_IMPORTS)

    unexpected = sorted(actual - allowed)
    assert not unexpected, "controller 跨模块依赖必须走对方 service（或在 LEGACY_CROSS_FEATURE_IMPORTS 登记并写明理由）：\n" + "\n".join(f"{src} -> {module}" for src, module in unexpected)

    stale = sorted(allowed - actual)
    assert not stale, "以下存量例外已不再被 import，请从 LEGACY_CROSS_FEATURE_IMPORTS 删除过期条目：\n" + "\n".join(f"{src} -> {module}" for src, module in stale)

    for (src, module), reason in LEGACY_CROSS_FEATURE_IMPORTS.items():
        assert reason.strip(), f"存量例外 {src} -> {module} 必须写明理由"


def test_legacy_controller_imports_do_not_directly_touch_foreign_models_or_crud() -> None:
    """controller 只能经 service 使用别的模块的数据；直接 import model/crud 的只允许是登记的例外。"""
    model_crud = sorted(pair for pair in _cross_feature_controller_imports() if pair[1].split(".")[-1] in {"model", "crud"})
    allowed_model_crud = sorted(pair for pair in LEGACY_CROSS_FEATURE_IMPORTS if pair[1].split(".")[-1] in {"model", "crud"})
    assert model_crud == allowed_model_crud


def test_service_layer_does_not_import_controllers() -> None:
    offenders: list[str] = []
    for path in _service_files():
        for lineno, module in _module_imports(path):
            if not module.startswith("app."):
                continue
            if _is_controller_module(module):
                offenders.append(f"{path.relative_to(BACKEND).as_posix()}:{lineno} -> {module}")
    assert not offenders, "service 层不得反向依赖 controller / router（分层倒置，易形成循环依赖）：\n" + "\n".join(offenders)
