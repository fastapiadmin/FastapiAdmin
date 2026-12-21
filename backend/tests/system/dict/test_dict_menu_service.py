"""字典缓存与菜单父级规则覆盖。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from app.core.exceptions import CustomException
from app.modules.system.dict.service import DictDataService
from app.modules.system.menu.service import MenuService


class Redis:
    def __init__(self, value=None): self.value = value; self.set_calls = []
    async def get(self, key): return self.value
    async def set(self, key, value, expire=None): self.set_calls.append((key, value, expire))


async def test_get_init_cache_cached_and_fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.redis_crud import RedisCURD
    async def get(_key): return '[{"a":1}]'
    monkeypatch.setattr(RedisCURD, "get", staticmethod(get))
    assert await DictDataService.get_init_cache(object(), "t") == [{"a": 1}]
    async def get_list(_key): return [{"a": 2}]
    monkeypatch.setattr(RedisCURD, "get", staticmethod(get_list))
    assert await DictDataService.get_init_cache(object(), "t") == [{"a": 2}]
    async def bad(_key): return "not-json"
    monkeypatch.setattr(RedisCURD, "get", staticmethod(bad))
    import app.modules.system.dict.service as mod
    class D:
        def __init__(self, *a, **k): pass
        async def get(self, **k): return None
    monkeypatch.setattr(mod, "DictTypeCRUD", D)
    with pytest.raises(CustomException, match="不存在"):
        await DictDataService.get_init_cache(object(), "t")


async def test_refresh_dict_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.dict.service as mod
    class D:
        def __init__(self, *a): pass
        async def get_list(self, **kw): return [SimpleNamespace(dict_sort=1, dict_label="A", dict_value="a", dict_type="t", dict_type_id=1)]
    monkeypatch.setattr(mod, "DictDataCRUD", D)
    import app.core.redis_crud as rc
    calls = []
    async def set_(key, value, expire=None): calls.append((key, value, expire))
    monkeypatch.setattr(rc.RedisCURD, "set", staticmethod(set_))
    s = DictDataService.__new__(DictDataService); s.auth = object(); s.db = object()
    await s._refresh_dict_cache(object(), "t")
    assert calls and calls[0][0].endswith(":1:t")


async def test_menu_parent_type(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    class M:
        def __init__(self, *a): pass
        async def get(self, **kw): return None
    monkeypatch.setattr(mod, "MenuCRUD", M)
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = object()
    await s._validate_parent_child_type(None, None)
    await s._validate_parent_child_type(None, 1)
    with pytest.raises(CustomException, match="顶级菜单"):
        await s._validate_parent_child_type(None, 3)
    with pytest.raises(CustomException, match="父级菜单不存在"):
        await s._validate_parent_child_type(1, 2)
    class M2(M):
        async def get(self, **kw): return SimpleNamespace(type=1)
    monkeypatch.setattr(mod, "MenuCRUD", M2)
    await s._validate_parent_child_type(1, 2)
    with pytest.raises(CustomException, match="目录下"):
        await s._validate_parent_child_type(1, 3)
    class M3(M):
        async def get(self, **kw): return SimpleNamespace(type=2)
    monkeypatch.setattr(mod, "MenuCRUD", M3)
    await s._validate_parent_child_type(1, 3)
    with pytest.raises(CustomException, match="按钮"):
        await s._validate_parent_child_type(1, 2)
    class M4(M):
        async def get(self, **kw): return SimpleNamespace(type=4)
    monkeypatch.setattr(mod, "MenuCRUD", M4)
    with pytest.raises(CustomException):
        await s._validate_parent_child_type(1, 2)


async def test_menu_parent_scope(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    class M:
        def __init__(self, *a): pass
        async def get(self, **kw): return SimpleNamespace(scope="web")
    monkeypatch.setattr(mod, "MenuCRUD", M)
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = object()
    await s._validate_parent_child_scope(None, None)
    await s._validate_parent_child_scope(1, "web")
    with pytest.raises(CustomException, match="可见范围"):
        await s._validate_parent_child_scope(1, "app")


async def test_menu_crud_branches(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.modules.system.menu.schema import MenuCreateSchema, MenuOutSchema, MenuUpdateSchema
    menu = MenuOutSchema(id=1, name="n", type=1, order=1, title="t", status=0, parent_id=None, route_name="n", route_path="/n", component_path="n/index", redirect="/n")
    class M:
        def __init__(self, *a): pass
        async def get(self, **kw): return None if kw.get("id") == 9 else menu
        async def get_or_404(self, **kw): return menu
        async def create(self, data): return menu
        async def update(self, **kw): return menu
        async def get_list(self, **kw): return [menu]
        async def delete(self, ids): self.deleted = ids
        async def set(self, **kw): self.set_data = kw
    monkeypatch.setattr(mod, "MenuCRUD", M)
    class DB:
        async def execute(self, *a, **k): return None
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = DB()
    async def noop(*a, **k): return None
    s._validate_parent_child_type = noop; s._validate_parent_child_scope = noop
    assert (await s.detail(1)).name == "n"
    assert (await s.tree())[0]["name"] == "n"
    assert (await s.create(MenuCreateSchema(name="n", type=1, order=1, route_name="n", route_path="/n", component_path="n/index", redirect="/n"))).name == "n"
    assert (await s.update(1, MenuUpdateSchema(name="n", type=1, order=1, route_name="n", route_path="/n", component_path="n/index", redirect="/n"))).name == "n"
    with pytest.raises(CustomException, match="不能为空"):
        await s.delete([])
    await s.delete([1])
    from app.core.base_schema import BatchSetAvailable
    await s.set_available(BatchSetAvailable(ids=[1], status=0))
    await s.set_available(BatchSetAvailable(ids=[1], status=1))


async def test_menu_detail_missing_and_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    class M:
        def __init__(self, *a): pass
        async def get(self, **kw):
            if kw.get("id") == 2: return None
            return SimpleNamespace(id=1, name="n", type=1, order=1, title="n", status=0, parent_id=2)
    monkeypatch.setattr(mod, "MenuCRUD", M)
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = object()
    with pytest.raises(CustomException, match="不存在"):
        await s.detail(2)


async def test_menu_delete_descendants_and_update_status(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.modules.system.menu.schema import MenuOutSchema, MenuUpdateSchema
    parent = MenuOutSchema(id=1, name="p", type=1, order=1, title="p", status=0, route_name="p", route_path="/p", component_path="p", redirect="/p")
    child = MenuOutSchema(id=2, name="c", type=2, order=1, title="c", status=0, parent_id=1, route_name="c", route_path="/p/c", component_path="c")
    class M:
        def __init__(self, *a): self.deleted = []
        async def get(self, **kw):
            if kw.get("id") == 99: return None
            return parent
        async def get_or_404(self, **kw): return parent
        async def get_list(self, **kw): return [parent, child]
        async def update(self, **kw): return parent
        async def delete(self, ids): self.deleted = ids
        async def set(self, **kw): return None
    monkeypatch.setattr(mod, "MenuCRUD", M)
    class DB:
        async def execute(self, *a, **k): return None
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = DB()
    async def noop(*a, **k): return None
    s._validate_parent_child_type = noop; s._validate_parent_child_scope = noop
    async def avail(data): return None
    s.set_available = avail
    await s.delete([1])
    assert await s.update(1, MenuUpdateSchema(name="p", type=1, order=1, title="p", status=1, route_name="p", route_path="/p", component_path="p", redirect="/p")) is not None


async def test_dict_init_cache_no_types(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.dict.service as mod
    class Ctx:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        def begin(self): return self
    class S:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
    class C:
        def __init__(self, *a): pass
        async def get_list(self): return []
    monkeypatch.setattr(mod, "async_db_session", lambda: Ctx())
    monkeypatch.setattr(mod, "DictTypeCRUD", C)
    await DictDataService.init_cache(object())


async def test_menu_create_duplicate(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.modules.system.menu.schema import MenuCreateSchema
    class M:
        def __init__(self, *a): pass
        async def get(self, **kw): return SimpleNamespace(id=1)
    monkeypatch.setattr(mod, "MenuCRUD", M)
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = object()
    with pytest.raises(CustomException, match="已存在"):
        await s.create(MenuCreateSchema(name="n", type=1, order=1, title="n", route_name="n", route_path="/n", component_path="n", redirect="/n"))


async def test_menu_update_missing_parent(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.modules.system.menu.schema import MenuUpdateSchema
    class M:
        def __init__(self, *a): pass
        async def get_or_404(self, **kw): return SimpleNamespace(id=1)
        async def get(self, **kw): return None
    monkeypatch.setattr(mod, "MenuCRUD", M)
    s = MenuService.__new__(MenuService); s.auth = object(); s.db = object()
    async def noop(*a, **k): return None
    s._validate_parent_child_type = noop; s._validate_parent_child_scope = noop
    with pytest.raises(CustomException, match="父级菜单不存在"):
        await s.update(1, MenuUpdateSchema(name="n", type=2, order=1, parent_id=99, route_name="n", route_path="/n", component_path="n"))


async def test_dict_init_cache_with_type(monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    import app.modules.system.dict.service as mod

    class S:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        def begin(self): return self
        async def execute(self, *a, **k): return None
    class Ctx:
        async def __aenter__(self): return S()
        async def __aexit__(self, *a): return False
    class T:
        def __init__(self, *a): pass
        async def get_list(self): return [SimpleNamespace(dict_type="t")]
    class D(T):
        async def get_list(self, **kw): return [SimpleNamespace(dict_sort=1, dict_label="A", dict_value="a", dict_type="t", dict_type_id=1)]
    written = []
    async def set_(key, value, expire=None): written.append(key)
    from app.core.redis_crud import RedisCURD
    monkeypatch.setattr(RedisCURD, "set", staticmethod(set_))
    monkeypatch.setattr(mod, "async_db_session", lambda: Ctx())
    monkeypatch.setattr(mod, "DictTypeCRUD", T)
    monkeypatch.setattr(mod, "DictDataCRUD", D)
    await mod.DictDataService.init_cache(object())
    assert written and written[0].endswith(":1:t")


async def test_dict_init_cache_batches_dict_data_query(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.dict.service as mod
    from app.common.enums import RedisInitKeyConfig
    from app.core.redis_crud import RedisCURD

    class S:
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        def begin(self): return self

    class Ctx:
        async def __aenter__(self): return S()
        async def __aexit__(self, *a): return False

    class T:
        def __init__(self, *a): pass
        async def get_list(self): return [
            SimpleNamespace(dict_type="t1", status=0),
            SimpleNamespace(dict_type="t2", status=0),
        ]

    data_queries = []

    class D:
        def __init__(self, *a): pass
        async def get_list(self, **kw):
            data_queries.append(kw)
            return [
                SimpleNamespace(dict_sort=1, dict_label="A", dict_value="a", dict_type="t1", dict_type_id=1, status=0),
                SimpleNamespace(dict_sort=2, dict_label="B", dict_value="b", dict_type="t2", dict_type_id=2, status=0),
            ]

    written = []

    async def set_(key, value, expire=None):
        written.append(key)

    monkeypatch.setattr(RedisCURD, "set", staticmethod(set_))
    monkeypatch.setattr(mod, "async_db_session", lambda: Ctx())
    monkeypatch.setattr(mod, "DictTypeCRUD", T)
    monkeypatch.setattr(mod, "DictDataCRUD", D)
    await mod.DictDataService.init_cache(object())

    assert len(data_queries) == 1
    assert set(written) == {
        f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:t1",
        f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:t2",
    }


async def test_menu_detail_parent_name(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.modules.system.menu.schema import MenuOutSchema
    child=MenuOutSchema(id=2,name="c",type=2,order=1,parent_id=1,route_name="c",route_path="/c",component_path="c")
    parent=MenuOutSchema(id=1,name="p",type=1,order=1,route_name="p",route_path="/p",component_path="p",redirect="/p")
    class M:
        def __init__(self,*a): pass
        async def get(self,**kw): return parent if kw.get("id")==1 else child
    monkeypatch.setattr(mod,"MenuCRUD",M)
    s=MenuService.__new__(MenuService); s.auth=object(); s.db=object()
    out=await s.detail(2)
    assert out.parent_name == "p"


async def test_menu_update_duplicate_title(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.modules.system.menu.schema import MenuUpdateSchema
    class M:
        def __init__(self,*a): pass
        async def get_or_404(self,**kw): return SimpleNamespace(id=1)
        async def get(self,**kw): return SimpleNamespace(id=2)
    monkeypatch.setattr(mod,"MenuCRUD",M)
    s=MenuService.__new__(MenuService); s.auth=object(); s.db=object()
    async def noop(*a,**k): return None
    s._validate_parent_child_type=noop; s._validate_parent_child_scope=noop
    with pytest.raises(CustomException, match="标题重复"):
        await s.update(1,MenuUpdateSchema(name="n",type=2,order=1,title="n",route_name="n",route_path="/n",component_path="n"))


async def test_menu_tree_empty(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    class M:
        def __init__(self,*a): pass
        async def get_list(self,**kw): return []
    monkeypatch.setattr(mod,"MenuCRUD",M)
    s=MenuService.__new__(MenuService); s.auth=object(); s.db=object()
    assert await s.tree() == []


async def test_menu_scope_parent_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    class M:
        def __init__(self,*a): pass
        async def get(self,**kw): return None
    monkeypatch.setattr(mod,"MenuCRUD",M)
    s=MenuService.__new__(MenuService); s.auth=object(); s.db=object()
    await s._validate_parent_child_scope(1,"web")


async def test_menu_batch_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.modules.system.menu.service as mod
    from app.core.base_schema import BatchSetAvailable
    from app.modules.system.menu.schema import MenuCreateSchema, MenuOutSchema, MenuUpdateSchema
    base=MenuOutSchema(id=1,name="p",type=1,order=1,route_name="p",route_path="/p",component_path="p",redirect="/p")
    class M:
        def __init__(self,*a): self.set_calls=[]
        async def get(self,**kw): return None
        async def create(self,data): return base
        async def update(self,**kw): return base
        async def get_list(self,**kw): return [base]
        async def set(self,**kw): self.set_calls.append(kw)
        async def get_or_404(self,**kw): return base
    m=M(); monkeypatch.setattr(mod,"MenuCRUD",lambda *a: m)
    s=MenuService.__new__(MenuService); s.auth=object(); s.db=object()
    async def noop(*a,**k): return None
    s._validate_parent_child_type=noop; s._validate_parent_child_scope=noop
    # title 为空，跳过同名检查
    assert (await s.create(MenuCreateSchema(name="x",type=2,order=1,route_name="x",route_path="/x",component_path="x"))).id == 1
    # update 不传 title/status，跳过重复与状态联动
    assert (await s.update(1,MenuUpdateSchema(name="x",type=2,order=1,route_name="x",route_path="/x",component_path="x"))).id == 1
    # 空批量启停仍调用 set
    await s.set_available(BatchSetAvailable(ids=[],status=0))
    assert m.set_calls
