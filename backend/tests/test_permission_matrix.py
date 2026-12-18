"""权限矩阵回归：后端权限、菜单种子、前端 v-hasPerm 不得漂移。"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend" / "web" / "src"
MENU_SEED = BACKEND / "sql" / "sys_menu.json"


def backend_permissions() -> set[str]:
    permissions: set[str] = set()
    candidates = sorted(
        path
        for path in (BACKEND / "app").rglob("*.py")
        if path.name == "controller.py" or path.name.endswith("_router.py")
    )
    for path in candidates:
        text = path.read_text(encoding="utf-8")
        for group in re.findall(r"AuthPermission\(\[([^\]]+)\]", text):
            for permission in re.findall(r"[\"']([^\"']+)[\"']", group):
                permissions.add(permission.replace("{P}", "module_task:workflow"))
    return permissions


def frontend_permissions() -> set[str]:
    permissions: set[str] = set()
    for path in FRONTEND.rglob("*.vue"):
        text = path.read_text(encoding="utf-8")
        for group in re.findall(r"v-hasPerm=[\"']\[([^\]]+)\]", text):
            permissions.update(re.findall(r"[\"']([^\"']+)[\"']", group))
    return permissions


def menu_permissions() -> set[str]:
    permissions: set[str] = set()

    def walk(items: list[dict]) -> None:
        for item in items:
            if item.get("permission"):
                permissions.add(item["permission"])
            walk(item.get("children") or [])

    walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))
    return permissions


def test_backend_permissions_exist_in_menu_seed() -> None:
    missing = backend_permissions() - menu_permissions()
    assert not missing, f"后端有权限但菜单种子缺失: {sorted(missing)}"


def test_frontend_permissions_exist_in_menu_seed() -> None:
    missing = frontend_permissions() - menu_permissions()
    assert not missing, f"前端按钮权限在菜单种子中不存在: {sorted(missing)}"


def test_ticket_menu_has_page_permissions() -> None:
    """工单已改为严格页面权限：菜单必须提供 view/query/search。"""
    def walk(items: list[dict]) -> set[str]:
        found: set[str] = set()
        for item in items:
            permission = item.get("permission") or ""
            if permission.startswith("module_system:ticket:"):
                found.add(permission)
            found.update(walk(item.get("children") or []))
        return found

    permissions = walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))
    assert {
        "module_system:ticket:view",
        "module_system:ticket:query",
        "module_system:ticket:search",
        "module_system:ticket:create",
        "module_system:ticket:update",
        "module_system:ticket:delete",
        "module_system:ticket:export",
        "module_system:ticket:comment",
    } <= permissions


def test_all_page_menu_seeds_have_access_permission() -> None:
    """所有 type=2 页面菜单必须有 access_permission，且有对应 view 按钮。"""
    def walk(items: list[dict]) -> list[str]:
        problems: list[str] = []
        for item in items:
            if item.get("type") == 2:
                access = item.get("access_permission")
                if not access:
                    problems.append(f"{item.get('name')} 缺少 access_permission")
                    continue
                buttons = {
                    child.get("permission")
                    for child in item.get("children") or []
                    if child.get("type") == 3
                }
                if access not in buttons:
                    problems.append(f"{item.get('name')} 缺少 view 按钮 {access}")
                if item.get("permission"):
                    problems.append(f"{item.get('name')} 菜单仍绑定 permission")
            problems.extend(walk(item.get("children") or []))
        return problems

    problems = walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))
    assert not problems, problems
