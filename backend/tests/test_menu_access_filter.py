"""菜单页面访问权限过滤测试。"""

from types import SimpleNamespace

from app.core.base_schema import AuthSchema
from app.modules.system.menu.schema import MenuOutSchema
from app.modules.system.user.service import UserService


def _menu(id: int, name: str, type_: int, parent_id: int | None = None, access: str | None = None):
    return MenuOutSchema.model_construct(
        id=id, name=name, type=type_, order=1, parent_id=parent_id, access_permission=access
    )


def test_filter_removes_menu_without_page_access_and_prunes_directory():
    auth = AuthSchema(user=SimpleNamespace(id=2, is_superuser=False), permissions=["module_task:ai:agent:view"])
    service = UserService(auth, None)  # type: ignore[arg-type]
    tree = [
        _menu(1, "任务管理", 1),
        _menu(2, "智能体", 2, 1, "module_task:ai:agent:view"),
        _menu(3, "团队", 2, 1, "module_task:ai:team:view"),
        _menu(4, "查询", 3, 2),
        _menu(5, "查询", 3, 3),
    ]
    filtered = service._filter_menus_by_access(tree)
    ids = {item.id for item in filtered}
    assert ids == {1, 2, 4}


def test_filter_keeps_legacy_menu_without_access_code():
    auth = AuthSchema(user=SimpleNamespace(id=2, is_superuser=False), permissions=[])
    service = UserService(auth, None)  # type: ignore[arg-type]
    filtered = service._filter_menus_by_access([_menu(1, "旧菜单", 2)])
    assert [item.id for item in filtered] == [1]
