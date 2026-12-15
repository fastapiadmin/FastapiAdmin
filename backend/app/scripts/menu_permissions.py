"""权限按钮命名与去重规则。"""

from __future__ import annotations

GENERIC = {"查看页面", "查询", "查询筛选", "新增", "编辑", "修改", "删除", "详情", "状态变更", "导出", "导入"}

# 旧 AI 中心把团队/技能/MCP 按钮重复挂在“智能体”页面下，迁移后删除。
_OLD_AI_PREFIXES = ("module_task:ai:team:", "module_task:ai:skill:", "module_task:ai:mcp:")


def should_delete(parent_route: str | None, permission: str | None, name: str) -> bool:
    route = parent_route or ""
    if route == "ai/agent" and permission and permission.startswith(_OLD_AI_PREFIXES):
        return True
    if route == "/system/ticket" and not permission:
        return True
    if route == "ai/memory" and permission == "module_task:ai:chat:detail":
        return True
    return False


def normalize_name(parent_name: str, parent_route: str | None, permission: str | None, name: str) -> str:
    perms = permission or ""
    explicit = {
        "module_generator:gencode:query": "查询代码生成",
        "module_generator:dblist:query": "查询数据库表",
        "module_system:dict_type:query": "查询字典类型",
        "module_system:dict_data:query": "查询字典数据",
        "module_system:log:query": "查询操作日志",
        "module_system:login_log:query": "查询登录日志",
        "module_task:ai:mcp:query": "查询 MCP",
        "module_task:ai:mcp:create": "新增 MCP",
        "module_task:ai:mcp:update": "编辑 MCP",
        "module_task:ai:mcp:delete": "删除 MCP",
        "module_task:ai:skill:query": "查询技能",
        "module_task:ai:skill:create": "新增技能",
        "module_task:ai:skill:update": "编辑技能",
        "module_task:ai:skill:delete": "删除技能",
        "module_task:ai:team:query": "查询团队",
        "module_task:ai:team:create": "新增团队",
        "module_task:ai:team:update": "编辑团队",
        "module_task:ai:team:delete": "删除团队",
        "module_task:ai:team:run": "运行团队",
        "module_task:workflow:update": "编辑流程编排",
        "module_task:workflow:approve": "审批流程编排",
    }
    if perms in explicit:
        return explicit[perms]
    if name not in GENERIC:
        return name
    label = parent_name.strip() or "当前页面"
    if name == "查看页面":
        return f"查看{label}页面"
    if name == "查询筛选":
        return f"筛选{label}"
    if name == "查询":
        return f"查询{label}"
    if name == "新增":
        return f"新增{label}"
    if name in {"编辑", "修改"}:
        return f"编辑{label}"
    if name == "删除":
        return f"删除{label}"
    if name == "详情":
        return f"查看{label}详情"
    if name == "状态变更":
        return f"变更{label}状态"
    if name == "导出":
        return f"导出{label}"
    if name == "导入":
        return f"导入{label}"
    return name
