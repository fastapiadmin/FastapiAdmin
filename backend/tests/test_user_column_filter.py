"""用户列表列权限字段过滤。"""

from app.modules.system.user.schema import UserOutSchema
from app.modules.system.user.service import UserService


def test_filter_user_columns_nulls_unauthorized_fields():
    item = UserOutSchema.model_construct(
        id=7,
        username="alice",
        name="Alice",
        avatar="/a.png",
        status=0,
        dept_id=2,
        dept_name="研发",
        gender="1",
        created_time="2026-01-01",
    )
    UserService._filter_user_columns(item, {"username", "status"})
    assert item.username == "alice"
    assert item.status == 0
    assert item.name is None
    assert item.avatar is None
    assert item.dept_id is None
    assert item.dept_name is None
    assert item.gender is None


def test_filter_user_columns_without_configuration_is_noop():
    item = UserOutSchema.model_construct(id=7, username="alice", name="Alice")
    UserService._filter_user_columns(item, None)
    assert item.name == "Alice"
