"""权限收集纯函数回归：登录快照与请求鉴权共用同一实现。"""

from types import SimpleNamespace

from app.core.permission import collect_role_permissions


def test_collect_filters_disabled_and_deleted():
    user = SimpleNamespace(
        is_superuser=False,
        roles=[
            SimpleNamespace(
                status=0,
                is_deleted=False,
                menus=[
                    SimpleNamespace(id=1, permission="a:query", status=0, is_deleted=False),
                    SimpleNamespace(id=2, permission="a:delete", status=1, is_deleted=False),
                    SimpleNamespace(id=3, permission="a:update", status=0, is_deleted=True),
                ],
            ),
            SimpleNamespace(status=1, is_deleted=False, menus=[SimpleNamespace(id=4, permission="b:query", status=0, is_deleted=False)]),
            SimpleNamespace(status=0, is_deleted=True, menus=[SimpleNamespace(id=5, permission="c:query", status=0, is_deleted=False)]),
        ],
    )
    permissions, menu_ids = collect_role_permissions(user)
    assert permissions == ["a:query"]
    assert menu_ids == [1]


def test_collect_superuser_empty():
    assert collect_role_permissions(SimpleNamespace(is_superuser=True, roles=[])) == ([], [])
