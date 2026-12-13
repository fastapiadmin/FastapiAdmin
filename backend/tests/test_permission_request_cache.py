"""数据权限请求级缓存：同一 AuthSchema 内不重复查角色/部门。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.permission import Permission


class _Rows:
    def __init__(self, rows):
        self._rows = rows

    def all(self):
        return self._rows


class _DB:
    def __init__(self):
        self.calls = 0

    async def execute(self, statement, *args, **kwargs):
        self.calls += 1
        sql = str(statement)
        if "data_scope_depts" in sql:
            return _Rows([])
        if "FROM sys_role" in sql:
            return _Rows([(2,)])
        return _Rows([(1, None), (2, 1), (3, 2)])


def _auth():
    return SimpleNamespace(user=SimpleNamespace(id=7, is_superuser=False, dept_id=1))


@pytest.mark.asyncio
async def test_data_scope_and_dept_tree_cached_per_request() -> None:
    auth = _auth()
    db = _DB()
    permission = Permission(SimpleNamespace(created_id=1), auth, db)

    assert await permission._load_user_data_scopes() == {2}
    assert await permission._load_user_data_scopes() == {2}
    assert db.calls == 1

    first = await permission._get_accessible_dept_ids({2})
    second = await permission._get_accessible_dept_ids({2})
    assert first == {1, 2, 3}
    assert second == first
    assert db.calls == 2
