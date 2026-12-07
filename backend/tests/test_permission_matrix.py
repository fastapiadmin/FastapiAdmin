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
    for path in (BACKEND / "app").rglob("controller.py"):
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


def test_ticket_menu_has_no_role_permission_gate() -> None:
    """工单已对所有登录用户开放，菜单不应再按 ticket 权限隐藏。"""
    def walk(items: list[dict]) -> list[str]:
        found: list[str] = []
        for item in items:
            permission = item.get("permission") or ""
            if permission.startswith("module_system:ticket:"):
                found.append(permission)
            found.extend(walk(item.get("children") or []))
        return found

    assert not walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))
