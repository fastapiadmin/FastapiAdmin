"""知识库文档可见性过滤与角色有效性测试。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from app.modules.task.ai.knowledge import service as knowledge_service


def _doc(name: str = "doc", visibility: str = "public", role_ids: list[int] | None = None) -> SimpleNamespace:
    meta: dict = {"visibility": visibility, "source": "manual"}
    if role_ids is not None:
        meta["role_ids"] = role_ids
    return SimpleNamespace(name=name, content="正文", meta_data=meta)


def _auth(is_superuser: bool = False, user_id: int = 7) -> SimpleNamespace:
    return SimpleNamespace(user=SimpleNamespace(id=user_id, is_superuser=is_superuser))


def test_doc_visible_branches() -> None:
    assert knowledge_service._doc_visible(_doc("pub", "public"), set())
    assert not knowledge_service._doc_visible(_doc("adm", "admin"), {1, 2})
    assert knowledge_service._doc_visible(_doc("role", "roles", [1, 2]), {2})
    assert not knowledge_service._doc_visible(_doc("role", "roles", [1, 2]), {3})
    assert not knowledge_service._doc_visible(_doc("role", "roles", []), {1})
    # 历史数据没有 visibility 时按 public 处理
    assert knowledge_service._doc_visible(_doc("legacy", "public"), set())
    assert not knowledge_service._doc_visible(_doc("weird", "unknown"), {1})


async def test_search_knowledge_requires_auth() -> None:
    with pytest.raises(Exception, match="鉴权"):
        await knowledge_service.search_knowledge("q", 5)
    with pytest.raises(Exception, match="鉴权"):
        await knowledge_service.search_knowledge("q", 5, SimpleNamespace())


class _FakeKnowledge:
    def __init__(self, docs: list[SimpleNamespace]) -> None:
        self.docs = docs
        self.max_results: int | None = None

    def search(self, query: str, max_results: int = 5) -> list[SimpleNamespace]:
        self.max_results = max_results
        return list(self.docs[:max_results])


async def test_search_knowledge_filters_by_role_for_regular_user(monkeypatch: pytest.MonkeyPatch) -> None:
    docs = [
        _doc("pub-1", "public"),
        _doc("role-1", "roles", [1]),
        _doc("role-99", "roles", [99]),
        _doc("admin-doc", "admin"),
        _doc("pub-2", "public"),
    ]
    fake = _FakeKnowledge(docs)

    async def fake_get_knowledge() -> _FakeKnowledge:
        return fake

    async def fake_role_ids(auth: SimpleNamespace) -> set[int]:
        return {1}

    monkeypatch.setattr(knowledge_service, "get_knowledge", fake_get_knowledge)
    monkeypatch.setattr(knowledge_service, "_user_role_ids", fake_role_ids)

    result = await knowledge_service.search_knowledge("q", 2, _auth())
    # 非超管多取候选（count*4）再做角色过滤，最后按 limit 截断
    assert fake.max_results == 8
    assert result["total"] == 2
    assert [item["title"] for item in result["items"]] == ["pub-1", "role-1"]


async def test_search_knowledge_superuser_is_not_filtered(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = _FakeKnowledge([_doc("admin-doc", "admin"), _doc("pub", "public")])

    async def fake_get_knowledge() -> _FakeKnowledge:
        return fake

    async def must_not_call(auth: SimpleNamespace) -> set[int]:
        raise AssertionError("超管不应查询角色")

    monkeypatch.setattr(knowledge_service, "get_knowledge", fake_get_knowledge)
    monkeypatch.setattr(knowledge_service, "_user_role_ids", must_not_call)

    result = await knowledge_service.search_knowledge("q", 5, _auth(is_superuser=True))
    assert fake.max_results == 5
    assert [item["title"] for item in result["items"]] == ["admin-doc", "pub"]


async def test_user_role_ids_ignores_disabled_and_deleted_roles(monkeypatch: pytest.MonkeyPatch) -> None:
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    import app.core.database as database

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.exec_driver_sql("CREATE TABLE sys_role (id INTEGER PRIMARY KEY, status INTEGER NOT NULL, is_deleted BOOLEAN NOT NULL)")
        await conn.exec_driver_sql("CREATE TABLE sys_user_roles (user_id INTEGER NOT NULL, role_id INTEGER NOT NULL)")
        await conn.exec_driver_sql("INSERT INTO sys_role (id, status, is_deleted) VALUES (1, 0, 0), (2, 1, 0), (3, 0, 1), (4, 0, 0)")
        await conn.exec_driver_sql("INSERT INTO sys_user_roles (user_id, role_id) VALUES (7, 1), (7, 2), (7, 3), (8, 4)")

    @asynccontextmanager
    async def fake_session():
        async with session_factory() as session:
            yield session

    monkeypatch.setattr(database, "async_db_session", fake_session)
    try:
        # 角色 2 停用、角色 3 已删除，都不再生效
        assert await knowledge_service._user_role_ids(_auth(user_id=7)) == {1}
        assert await knowledge_service._user_role_ids(_auth(user_id=8)) == {4}
        assert await knowledge_service._user_role_ids(_auth(user_id=999)) == set()
    finally:
        await engine.dispose()
