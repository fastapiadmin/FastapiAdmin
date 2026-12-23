"""AI 会话 CRUD 数据层分支。"""

from __future__ import annotations

import pytest

from app.core.exceptions import CustomException
from app.modules.ai.chat.crud import ChatSessionCRUD
from app.modules.ai.chat.schema import ChatSessionCreateSchema, ChatSessionUpdateSchema


def _crud(db):
    c = ChatSessionCRUD.__new__(ChatSessionCRUD)
    c.auth = object(); c.user_id = "u"; c.team_id = "t"; c.db = db
    return c


async def test_get_by_id_success_and_error() -> None:
    class DB:
        async def get_session(self, **kw): return "s"
    assert await _crud(DB()).get_by_id("x") == "s"
    class Bad:
        async def get_session(self, **kw): raise RuntimeError()
    assert await _crud(Bad()).get_by_id("x") is None


async def test_list_page_tuple_and_title() -> None:
    class DB:
        def __init__(self):
            self.calls = []

        async def get_sessions(self, **kw):
            self.calls.append(kw)
            if kw.get("filter_expr"):
                return ([{"session_data": '{"session_name":"Alpha"}'}], 1)
            return ([{"session_data": '{"session_name":"Alpha"}'}, {"session_data": '{"session_name":"Beta"}'}], 2)

    db = DB()
    rows, total = await _crud(db).list_page(1, 10)
    assert total == 2 and len(rows) == 2
    assert db.calls[0]["page"] == 1 and db.calls[0]["limit"] == 10
    assert db.calls[0]["filter_expr"] is None

    rows, total = await _crud(db).list_page(
        2, 5, title="  alp  ", order_by=[{"created_time": "asc"}]
    )
    assert total == 1 and len(rows) == 1
    call = db.calls[1]
    assert call["filter_expr"] == {"op": "CONTAINS", "key": "session_name", "value": "alp"}
    assert call["page"] == 2 and call["limit"] == 5
    assert call["sort_by"] == "created_at" and call["sort_order"] == "asc"


async def test_create_rename_delete() -> None:
    class DB:
        def __init__(self): self.renamed = []; self.deleted = []
        async def upsert_session(self, session): return session
        async def rename_session(self, **kw): self.renamed.append(kw); return True
        async def delete_sessions(self, **kw): self.deleted.append(kw)
    db = DB(); c = _crud(db)
    session = await c.create(ChatSessionCreateSchema(title="T"))
    assert session.session_data["session_name"] == "T"
    await c.rename("s", ChatSessionUpdateSchema(title="N"))
    assert db.renamed[0]["session_name"] == "N"
    await c.delete(["s"])
    assert db.deleted[0] == {"session_ids": ["s"], "user_id": "u"}


async def test_rename_missing_and_delete_error() -> None:
    class DB:
        async def rename_session(self, **kw): return None
        async def delete_sessions(self, **kw): raise RuntimeError()
    c = _crud(DB())
    with pytest.raises(CustomException, match="会话不存在"):
        await c.rename("s", ChatSessionUpdateSchema(title="N"))
    with pytest.raises(RuntimeError):
        await c.delete(["s"])


async def test_get_existing_ids_batches_and_scopes_to_user() -> None:
    class DB:
        def __init__(self): self.calls = []

        async def get_sessions(self, *, user_id, filter_expr, deserialize, session_type, include_runs=True):
            self.calls.append((user_id, list(filter_expr["values"]), deserialize, session_type, include_runs))
            return [{"session_id": value} for value in filter_expr["values"] if value != "missing"], 1

    db = DB()
    session_ids = [f"s{i}" for i in range(205)] + ["missing"]
    existing = await _crud(db).get_existing_ids(session_ids)

    assert "missing" not in existing and "s204" in existing
    assert len(db.calls) == 3
    assert sum(len(call[1]) for call in db.calls) == 206
    assert all(1 <= len(call[1]) <= 100 for call in db.calls)
    assert all(call[0] == "u" and call[2] is False and call[4] is False for call in db.calls)
    assert all(call[3] is ChatSessionCRUD.SESSION_TYPE for call in db.calls)


async def test_get_run_counts_groups_sessions() -> None:
    class Result:
        def all(self): return [("s1", 2), ("s2", 3)]

    class Session:
        async def execute(self, stmt, params):
            assert "GROUP BY session_id" in str(stmt)
            assert set(params.values()) == {"s1", "s2"}
            return Result()

    class Context:
        async def __aenter__(self): return Session()
        async def __aexit__(self, *args): return None

    class Factory:
        def __call__(self): return Context()

    class DB:
        runs_table_name = "agno_runs"
        async_session_factory = Factory()

        async def get_sessions(self, **kw):
            return [{"session_id": "s1"}, {"session_id": "s2"}], 2

    rows, _ = await _crud(DB()).list_page(1, 10)
    assert [row["run_count"] for row in rows] == [2, 3]
