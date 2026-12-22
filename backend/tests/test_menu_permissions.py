"""菜单权限种子与公共文件权限回归测试。"""

import json
from pathlib import Path

MENU_SEED = Path(__file__).resolve().parents[1] / "sql" / "sys_menu.json"


def _walk(nodes):
    for node in nodes:
        yield node
        yield from _walk(node.get("children") or [])


def test_common_file_permissions_are_assignable() -> None:
    permissions = {n.get("permission") for n in _walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))}
    assert "module_common:file:upload" in permissions
    assert "module_common:file:download" in permissions


def test_detail_permissions_exist() -> None:
    permissions = {n.get("permission") for n in _walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))}
    assert "module_system:log:detail" in permissions
    assert "module_monitor:cache:detail" in permissions



def test_ops_module_permissions_removed() -> None:
    permissions = {n.get("permission") for n in _walk(json.loads(MENU_SEED.read_text(encoding="utf-8")))}
    assert not any((p or "").startswith("module_ops:") for p in permissions)


def test_app_menu_scope_matches_mobile_tabs() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    app_menus = [n for n in seed if n.get("scope") == "app"]
    assert [n.get("name") for n in app_menus] == ["首页", "工作台", "我的"]
    assert [n.get("route_name") for n in app_menus] == ["AppHome", "AppWork", "AppMine"]


def test_official_site_is_external_link_not_embedded_page() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    nodes = list(_walk(seed))
    assert not any(n.get("component_path") == "module_swagger/docs/index" for n in nodes)
    official = next(n for n in nodes if n.get("route_name") == "OfficialSite")
    assert official["type"] == 4
    assert official["link"] == "https://service.fastapiadmin.com/"
    assert official["is_iframe"] is False


def test_cronjob_menu_is_merged() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    cronjob = next(n for n in _walk(seed) if n.get("route_name") == "Cronjob")
    assert cronjob["type"] == 2
    assert cronjob["component_path"] == "module_task/cronjob/index"
    assert cronjob["permission"] is None
    assert cronjob["redirect"] is None
    assert not any(n.get("route_name") in {"Job", "Node"} for n in _walk(seed))
    permissions = {n.get("permission") for n in cronjob["children"]}
    assert "module_task:cronjob:job:query" in permissions
    assert "module_task:cronjob:node:create" in permissions


def test_system_menu_is_grouped() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    system = next(n for n in seed if n.get("name") == "系统管理")
    assert [n.get("name") for n in system["children"]] == ["组织与权限", "系统配置", "内容与审计"]
    for group in system["children"]:
        assert group["type"] == 1
        assert group["children"]
        for child in group["children"]:
            assert child["route_path"].startswith("/system/")


def test_ai_memory_menu_is_renamed() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    memory = next(n for n in _walk(seed) if n.get("route_name") == "Memory")
    assert memory["name"] == "AI 会话记录"


def test_ai_menus_are_grouped_under_workbench_directory() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    workbench = next(n for n in seed if n.get("route_name") == "AiWorkbench")
    assert workbench["name"] == "AI 工作台"
    assert workbench["type"] == 1
    assert workbench["route_path"] == "/ai"
    assert workbench["redirect"] == "/ai/chat"
    assert workbench["component_path"] is None
    assert workbench["access_permission"] is None
    assert workbench["always_show"] is True
    assert workbench["hidden"] is False
    assert workbench["order"] == 5

    children = workbench["children"]
    assert [n["name"] for n in children] == [
        "AI 对话",
        "AI 会话记录",
        "智能体",
        "智能团队",
        "技能",
        "MCP 服务",
        "AI 工作流",
        "AI 运行记录",
    ]
    assert [n["route_name"] for n in children] == [
        "Chat",
        "Memory",
        "AiAgentCenter",
        "AiTeamCenter",
        "AiSkillCenter",
        "AiMcpCenter",
        "AiWorkflowCenter",
        "AiRunLog",
    ]
    assert [n["route_path"] for n in children] == [
        "chat",
        "memory",
        "agent",
        "team",
        "skill",
        "mcp",
        "workflow",
        "run",
    ]
    assert [n["order"] for n in children] == list(range(1, 9))
    assert all(n["type"] == 2 and n["hidden"] is False for n in children)
    assert all(n["component_path"].startswith("module_ai/") for n in children)
    assert {n["component_path"] for n in children} == {
        "module_ai/agent/index",
        "module_ai/chat/index",
        "module_ai/mcp/index",
        "module_ai/memory/index",
        "module_ai/run/index",
        "module_ai/skill/index",
        "module_ai/team/index",
        "module_ai/workflow/index",
    }
    assert all(n.get("children") for n in children)
    assert not any((n.get("route_path") or "").startswith("ai/") for n in _walk(seed))
    task = next(n for n in seed if n.get("route_path") == "/task")
    assert not any((n.get("route_path") or "").startswith("ai/") for n in task["children"])


def test_approval_center_menu_is_under_task_and_seeded() -> None:
    seed = json.loads(MENU_SEED.read_text(encoding="utf-8"))
    task = next(n for n in seed if n.get("name") == "任务管理")
    approval = next(n for n in task["children"] if n.get("route_name") == "Approval")
    assert approval["name"] == "审批中心"
    assert approval["type"] == 2
    assert approval["route_path"] == "approval"
    assert approval["component_path"] == "module_task/approval/index"
    assert approval["access_permission"] == "module_task:approval:view"
    assert [b["permission"] for b in approval["children"]] == [
        "module_task:approval:view",
        "module_task:approval:manage",
    ]
