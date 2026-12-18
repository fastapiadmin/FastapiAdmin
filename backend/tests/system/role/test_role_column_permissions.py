"""角色列权限 schema。"""

from app.modules.system.role.schema import RolePermissionSettingSchema


def test_role_permission_accepts_column_permissions() -> None:
    data = RolePermissionSettingSchema(
        role_ids=[2],
        menu_ids=[21],
        data_scope=1,
        column_permissions={"/system/user": ["username", "name", "status"]},
    )
    assert data.column_permissions["/system/user"] == ["username", "name", "status"]


def test_role_permission_column_permissions_default_empty() -> None:
    data = RolePermissionSettingSchema(role_ids=[2], menu_ids=[21], data_scope=1)
    assert data.column_permissions == {}
