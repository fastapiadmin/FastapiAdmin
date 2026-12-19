"""用户批量导入的预取、密码哈希与行数上限。"""

from types import SimpleNamespace

import pytest

import app.modules.system.user.service as mod
from app.core.exceptions import CustomException
from app.modules.system.user.schema import UserUpdateSchema
from app.modules.system.user.service import UserService


class _File:
    async def read(self) -> bytes:
        return b"excel"

    async def close(self) -> None:
        return None


def _row(username: str, dept_id: int = 1) -> dict:
    return {
        "部门编号": dept_id,
        "账号": username,
        "昵称": "N",
        "邮箱": None,
        "手机号": None,
        "性别": "男",
        "状态": "正常",
    }


def _setup(monkeypatch: pytest.MonkeyPatch, rows: list[dict], existing: list[SimpleNamespace]):
    state = {"hash_calls": [], "create_calls": [], "update_calls": [], "dept_search": [], "user_search": []}

    class FakeExcel:
        @staticmethod
        async def aread_excel_to_dicts(contents):
            return rows

    class FakeDeptCRUD:
        def __init__(self, *args) -> None:
            pass

        async def get_list(self, search=None, **kwargs):
            state["dept_search"].append(search)
            return [SimpleNamespace(id=1)]

        async def get(self, **kwargs):
            raise AssertionError("批量导入不应逐行查询部门")

    class FakeUserCRUD:
        def __init__(self, *args) -> None:
            pass

        async def get_list(self, search=None, **kwargs):
            state["user_search"].append(search)
            return list(existing)

        async def get(self, **kwargs):
            raise AssertionError("批量导入不应逐行查询用户")

        async def create(self, **kwargs):
            state["create_calls"].append(kwargs)
            return SimpleNamespace(id=101, username=kwargs["data"]["username"], is_superuser=False)

        async def update(self, **kwargs):
            state["update_calls"].append(kwargs)
            return SimpleNamespace(id=10)

    class FakePwdUtil:
        @staticmethod
        async def ahash_password(password: str) -> str:
            state["hash_calls"].append(password)
            return "Hashed123!x"

    monkeypatch.setattr(mod, "ExcelUtil", FakeExcel)
    monkeypatch.setattr(mod, "DeptCRUD", FakeDeptCRUD)
    monkeypatch.setattr(mod, "UserCRUD", FakeUserCRUD)
    monkeypatch.setattr(mod, "PwdUtil", FakePwdUtil)

    svc = UserService.__new__(UserService)
    svc.auth = SimpleNamespace(user=SimpleNamespace(id=1))
    svc.db = object()

    async def noop(*args, **kwargs):
        return None

    svc._set_user_roles = noop
    svc._set_user_positions = noop
    return svc, state


async def test_import_prefetches_and_hashes_only_new_users(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [
        _row("newone"),
        _row("existing"),
        _row("missingdept", dept_id=2),
        _row("newone"),
    ]
    svc, state = _setup(
        monkeypatch,
        rows,
        [SimpleNamespace(id=10, username="existing", is_superuser=False)],
    )

    result = await svc.batch_import(_File(), update_support=False)

    assert "成功导入 1 条数据" in result
    assert "用户 newone 已存在" in result
    assert "部门ID 2 不存在" in result
    assert state["dept_search"] == [{"id": ("in", [1, 2])}]
    assert len(state["user_search"]) == 1
    assert set(state["user_search"][0]["username"][1]) == {"newone", "existing", "missingdept"}
    assert state["hash_calls"] == [mod.settings.PASSWORD_IMPORT_DEFAULT]
    assert len(state["create_calls"]) == 1
    assert state["create_calls"][0]["data"]["password"] == "Hashed123!x"
    assert state["update_calls"] == []


async def test_import_update_support_does_not_reset_password(monkeypatch: pytest.MonkeyPatch) -> None:
    svc, state = _setup(
        monkeypatch,
        [_row("existing")],
        [SimpleNamespace(id=10, username="existing", is_superuser=False)],
    )

    result = await svc.batch_import(_File(), update_support=True)

    assert "成功导入 1 条数据" in result
    assert state["hash_calls"] == []
    assert len(state["update_calls"]) == 1
    update_data = state["update_calls"][0]["data"]
    assert isinstance(update_data, UserUpdateSchema)
    assert "password" not in update_data.model_dump(exclude_none=True)


async def test_import_rejects_more_than_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    rows = [_row(f"user{i}") for i in range(1001)]
    svc, _state = _setup(monkeypatch, rows, [])

    with pytest.raises(CustomException, match="1000"):
        await svc.batch_import(_File())
