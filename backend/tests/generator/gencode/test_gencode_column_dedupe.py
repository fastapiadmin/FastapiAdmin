"""代码生成器同名列去重防护回归（issue IL5JOX 字段重复）。"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from app.modules.generator.gencode.service import (
    GenTableService,
    _dedupe_columns_by_name,
    _unique_submitted_columns,
)


def test_dedupe_columns_by_name_keeps_last_and_returns_removed_ids() -> None:
    columns = [
        SimpleNamespace(id=1, column_name="a"),
        SimpleNamespace(id=2, column_name="b"),
        SimpleNamespace(id=3, column_name="a"),
    ]
    kept, removed = _dedupe_columns_by_name(columns)
    assert [column.id for column in kept] == [2, 3]
    assert removed == [1]

    kept, removed = _dedupe_columns_by_name(columns, {1})
    assert [column.id for column in kept] == [1, 2]
    assert removed == [3]


def test_unique_submitted_columns_prefers_row_with_id() -> None:
    columns = [
        SimpleNamespace(column_name="a"),
        SimpleNamespace(id=9, column_name="a"),
        SimpleNamespace(id=5, column_name="b"),
        SimpleNamespace(column_name="b"),
    ]
    result = _unique_submitted_columns(columns)
    assert [(getattr(column, "id", None), column.column_name) for column in result] == [
        (9, "a"),
        (5, "b"),
    ]


async def test_update_gen_table_removes_duplicate_rows_and_submitted_duplicates(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.generator.gencode import service as mod
    from app.modules.generator.gencode.schema import (
        GenTableColumnOutSchema,
        GenTableOutSchema,
        GenTableSchema,
    )

    service = GenTableService.__new__(GenTableService)
    service.auth = object()
    service.db = object()

    async def get_gen_table_by_id(table_id: int) -> GenTableOutSchema:
        return GenTableOutSchema(id=1, table_name="demo")

    service.get_gen_table_by_id = get_gen_table_by_id

    class TableCRUD:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def edit_gen_table(self, *args: Any) -> bool:
            return True

        async def get_gen_table_by_id(self, *args: Any, **kwargs: Any) -> dict[str, Any]:
            return {"id": 1, "table_name": "demo"}

    calls: list[tuple[str, Any]] = []

    class ColumnCRUD:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def list_gen_table_column_crud(self, **kwargs: Any) -> list[Any]:
            return [
                SimpleNamespace(id=1, column_name="a"),
                SimpleNamespace(id=2, column_name="a"),
                SimpleNamespace(id=3, column_name="b"),
            ]

        async def update_gen_table_columns_bulk(self, updates: list[Any]) -> None:
            calls.append(("update", [column_id for column_id, _ in updates]))

        async def create_gen_table_columns_bulk(self, columns: list[Any]) -> None:
            calls.append(("create", [column.column_name for column in columns]))

        async def delete_gen_table_column_by_column_id_crud(self, ids: list[int]) -> None:
            calls.append(("delete", ids))

    async def noop(*args: Any, **kwargs: Any) -> None:
        return None

    monkeypatch.setattr(mod, "GenTableCRUD", TableCRUD)
    monkeypatch.setattr(mod, "GenTableColumnCRUD", ColumnCRUD)
    service._assert_parent_menu_is_catalog = noop
    service.set_pk_column = noop
    service.hydrate_sub_table = noop

    submitted = [
        GenTableColumnOutSchema(id=1, column_name="a", column_type="int"),
        GenTableColumnOutSchema(id=4, column_name="a", column_type="int"),
    ]
    out = await service.update_gen_table(GenTableSchema(table_name="demo", columns=submitted), 1)

    assert out.table_name == "demo"
    assert ("update", [1]) in calls
    assert not any(kind == "create" for kind, _ in calls)
    assert any(kind == "delete" and set(ids) == {2, 3} for kind, ids in calls)


async def test_sync_db_deletes_historical_duplicate_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.generator.gencode import service as mod
    from app.modules.generator.gencode.schema import (
        GenTableColumnOutSchema,
        GenTableOutSchema,
    )

    table = GenTableOutSchema(
        id=1,
        table_name="demo",
        columns=[
            GenTableColumnOutSchema(id=1, column_name="a", column_type="int"),
            GenTableColumnOutSchema(id=2, column_name="a", column_type="int"),
            GenTableColumnOutSchema(id=3, column_name="gone", column_type="int"),
        ],
    )

    class TableCRUD:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def get_gen_table_by_name(self, *args: Any, **kwargs: Any) -> GenTableOutSchema:
            return table

    calls: list[tuple[str, Any]] = []

    class ColumnCRUD:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        async def update_gen_table_columns_bulk(self, updates: list[Any]) -> None:
            calls.append(("update", [column_id for column_id, _ in updates]))

        async def create_gen_table_columns_bulk(self, columns: list[Any]) -> None:
            calls.append(("create", [column.column_name for column in columns]))

        async def delete_gen_table_column_by_column_id_crud(self, ids: list[int]) -> None:
            calls.append(("delete", ids))

    async def db_columns(table_name: str) -> list[GenTableColumnOutSchema]:
        return [GenTableColumnOutSchema(column_name="a", column_type="int")]

    monkeypatch.setattr(mod, "GenTableCRUD", TableCRUD)
    monkeypatch.setattr(mod, "GenTableColumnCRUD", ColumnCRUD)
    monkeypatch.setattr(mod.GenUtils, "init_column_field", staticmethod(lambda column, table: None))

    service = GenTableService.__new__(GenTableService)
    service.auth = object()
    service.db = object()
    service._get_db_table_columns = db_columns

    await service.sync_db("demo")

    assert ("update", [2]) in calls
    assert not any(kind == "create" for kind, _ in calls)
    assert any(kind == "delete" and set(ids) == {1, 3} for kind, ids in calls)
