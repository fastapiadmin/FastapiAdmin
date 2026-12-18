"""初始化种子数据逻辑（DB 以轻量 fake 替代）。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.scripts.initialize import InitializeData


class _Result:
    def __init__(self, rows=None, scalar=0):
        self._rows = rows or []; self._scalar = scalar
    def all(self): return self._rows
    def scalar(self): return self._scalar


async def test_init_data_skips_empty_and_existing(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.system.dict.model import DictDataModel
    svc = object.__new__(InitializeData)
    svc.prepare_init_models = [DictDataModel]
    monkeypatch.setattr(svc, "_InitializeData__load_json", lambda name: [])
    class DB:
        async def execute(self,*a,**k): return _Result(scalar=1)
    await svc._InitializeData__init_data(DB())


async def test_init_data_existing_rows_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.system.dict.model import DictDataModel
    svc = object.__new__(InitializeData); svc.prepare_init_models=[DictDataModel]
    monkeypatch.setattr(svc, "_InitializeData__load_json", lambda name: [{"dict_label":"x"}])
    class DB:
        async def execute(self,*a,**k): return _Result(scalar=1)
    await svc._InitializeData__init_data(DB())


async def test_create_dict_data_objs(monkeypatch: pytest.MonkeyPatch) -> None:
    class DB:
        async def execute(self,*a,**k): return _Result(rows=[("k", 1)])
    objs = await InitializeData._InitializeData__create_dict_data_objs(DB(), [{"dict_type":"k","dict_label":"x"},{"dict_type":"missing"},{"dict_type":1}])
    assert len(objs) == 1 and objs[0].dict_type_id == 1


def test_create_objects_with_children() -> None:
    class M:
        def __init__(self, **kw): self.__dict__.update(kw)
    objs = InitializeData._InitializeData__create_objects_with_children([{"name":"p","children":[{"name":"c"}]}], M)
    assert objs[0].name == "p" and objs[0].children[0].name == "c"


def test_load_json_missing(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.scripts.initialize.SCRIPT_DIR", tmp_path)
    assert InitializeData._InitializeData__load_json("nope") == []


async def test_init_data_writes_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.modules.system.dict.model import DictDataModel
    svc = object.__new__(InitializeData); svc.prepare_init_models=[DictDataModel]
    monkeypatch.setattr(svc, "_InitializeData__load_json", lambda name: [{"dict_type":"k","dict_label":"x"}])
    class R:
        def __init__(self,rows=None,scalar=0): self._rows=rows or []; self._scalar=scalar
        def all(self): return self._rows
        def scalar(self): return self._scalar
    class DB:
        def __init__(self): self.added=[]; self.flushed=False
        async def execute(self,*a,**k):
            return R(rows=[("k",1)]) if "dict_type" in str(a[0]).lower() else R(scalar=0)
        def add_all(self,objs): self.added.extend(objs)
        async def flush(self): self.flushed=True
    db=DB(); await svc._InitializeData__init_data(db)
    assert db.added and db.flushed


def test_autogen_migration_branches(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    import alembic.command as cmd
    monkeypatch.setattr("app.scripts.initialize.ALEMBIC_VERSION_DIR", tmp_path)
    svc = InitializeData()
    monkeypatch.setattr(cmd, "revision", lambda *a, **k: None)
    assert svc._InitializeData__autogen_migration(object()) is False
    def safe(*a, **k): (tmp_path / "m.py").write_text("def upgrade():\n    pass")
    monkeypatch.setattr(cmd, "revision", safe)
    assert svc._InitializeData__autogen_migration(object()) is True
    (tmp_path / ".keep").write_text("")
    def danger(*a, **k): (tmp_path / "d.py").write_text("def upgrade():\n    op.drop_table('x')")
    monkeypatch.setattr(cmd, "revision", danger)
    assert svc._InitializeData__autogen_migration(object()) is None
    assert not (tmp_path / "d.py").exists()
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(cmd, "revision", boom)
    assert svc._InitializeData__autogen_migration(object()) is None


async def test_clear_alembic_version(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.scripts.initialize as I
    class Ctx:
        def __init__(self, rows): self.rows = rows
        async def __aenter__(self): return self
        async def __aexit__(self,*a): return False
        async def execute(self,*a,**k): return self.rows
        async def run_sync(self, fn): return fn(None)
    class Eng:
        def __init__(self, rows): self.rows=rows
        def begin(self): return Ctx(self.rows)
    import alembic.script as scr
    class Script:
        def __init__(self,*a,**k): pass
        def walk_revisions(self): return [SimpleNamespace(revision="known")]
    monkeypatch.setattr(scr.ScriptDirectory, "from_config", classmethod(lambda cls, cfg: Script()))
    monkeypatch.setattr(I, "inspect", lambda c: SimpleNamespace(has_table=lambda n: True))
    monkeypatch.setattr(I, "async_engine", Eng([]))
    await InitializeData._InitializeData__clear_unresolvable_alembic_version(object())
    monkeypatch.setattr(I, "async_engine", Eng([("known",), ("stale",)]))
    await InitializeData._InitializeData__clear_unresolvable_alembic_version(object())


async def test_ticket_permission_cleanup_keeps_buttons() -> None:
    """启动清理只应清工单页面权限，绝不能清按钮权限。"""
    from sqlalchemy import select
    from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

    from app.modules.system.menu.model import MenuModel

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(MenuModel.__table__.create)
    try:
        async with AsyncSession(engine) as db:
            page = MenuModel(
                uuid="ticket-page",
                name="工单管理",
                type=2,
                permission="module_system:ticket:view",
                route_path="/system/ticket",
            )
            button = MenuModel(
                uuid="ticket-button",
                name="查看工单管理页面",
                type=3,
                permission="module_system:ticket:view",
            )
            db.add_all([page, button])
            await db.flush()
            button.parent_id = page.id
            await db.commit()

            await InitializeData._InitializeData__ensure_ticket_menu_public(db)
            await db.commit()

            rows = (await db.execute(select(MenuModel).order_by(MenuModel.id))).scalars().all()
            assert rows[0].type == 2 and rows[0].permission is None
            assert rows[1].type == 3 and rows[1].permission == "module_system:ticket:view"
    finally:
        await engine.dispose()
