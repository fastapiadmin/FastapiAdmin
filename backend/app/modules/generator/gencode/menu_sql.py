"""生成「下载 ZIP」附带的菜单初始化 SQL。

与 ``generate_code`` 的「写入本地」创建规则保持一致：

- 目录菜单：``name=module_name``，挂在上菜单（或不挂），路由首段为包名；
- 功能菜单：``permission={package}:{module}:query``，路由 ``/{package}/{module}``；
- 9 个按钮权限。

SQL 按当前数据库方言编译（mysql/postgres/sqlite），并且每条 INSERT 都带
``WHERE NOT EXISTS`` 条件，重复执行不会插入重复菜单。父级使用子查询按
(name, type, parent) 定位，因此不依赖自增 id 的具体值。
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import Integer, and_, exists, func, insert, literal, select
from sqlalchemy.dialects.mysql import dialect as mysql_dialect
from sqlalchemy.dialects.postgresql import dialect as postgresql_dialect
from sqlalchemy.dialects.sqlite import dialect as sqlite_dialect

from app.modules.system.menu.model import MenuModel
from app.utils.common_util import CamelCaseUtil

from .schema import GenTableOutSchema

_MENU_TABLE = MenuModel.__table__

# 只写非空约束必需字段 + 与 generate_code 创建菜单时显式赋值的字段。
# 其余可空字段（params/link/active_path/...）留空即可。
_INSERT_FIELDS: tuple[str, ...] = (
    "uuid",
    "is_deleted",
    "created_time",
    "updated_time",
    "name",
    "type",
    "order",
    "permission",
    "icon",
    "route_name",
    "route_path",
    "component_path",
    "redirect",
    "title",
    "hidden",
    "keep_alive",
    "always_show",
    "affix",
    "is_iframe",
    "is_hide_tab",
    "show_badge",
    "scope",
    "status",
    "description",
    "parent_id",
)

_BUTTONS: tuple[tuple[str, str], ...] = (
    ("查询", "query"),
    ("详情", "detail"),
    ("新增", "create"),
    ("修改", "update"),
    ("删除", "delete"),
    ("批量状态修改", "patch"),
    ("导出", "export"),
    ("导入", "import"),
    ("下载导入模板", "download"),
)

_DIALECTS: dict[str, Any] = {
    "mysql": mysql_dialect(),
    "postgres": postgresql_dialect(),
    "sqlite": sqlite_dialect(),
}


def _group_and(conditions: list[Any]) -> Any:
    if len(conditions) == 1:
        return conditions[0]
    return and_(*conditions)


def build_menu_sql(gen_table: GenTableOutSchema, database_type: str | None = None) -> str | None:
    """按 ``generate_code`` 的菜单规则生成可重复执行的 INSERT 语句。

    参数:
    - gen_table: 生成器业务表配置（``package_name`` 需已按上级菜单规则校正）。
    - database_type: mysql / postgres / sqlite；默认使用当前配置。

    返回:
    - SQL 文本；缺少包名/模块名/功能名时返回 None（不写 menu.sql）。
    """
    from app.config.setting import settings

    package_name = (gen_table.package_name or "").strip()
    module_name = (gen_table.module_name or "").strip()
    function_name = (gen_table.function_name or "").strip()
    if not package_name or not module_name or not function_name:
        return None
    if not package_name.startswith("module_"):
        package_name = f"module_{package_name}"

    permission_prefix = f"{package_name}:{module_name}"
    route_first = package_name
    parent_catalog_id = gen_table.parent_menu_id

    table = _MENU_TABLE
    if parent_catalog_id is None:
        parent_condition = table.c.parent_id.is_(None)
    else:
        parent_condition = table.c.parent_id == literal(parent_catalog_id, Integer)

    dir_conditions = [
        table.c.name == literal(module_name),
        table.c.type == literal(1),
        table.c.is_deleted == literal(False),
        parent_condition,
    ]
    dir_guard = _group_and(dir_conditions)
    dir_id = select(table.c.id).where(dir_guard).limit(1).scalar_subquery()

    menu_conditions = [
        table.c.name == literal(function_name),
        table.c.type == literal(2),
        table.c.is_deleted == literal(False),
        table.c.parent_id == dir_id,
    ]
    menu_guard = _group_and(menu_conditions)
    menu_id = select(table.c.id).where(menu_guard).limit(1).scalar_subquery()

    statements: list[Any] = []

    def _append_insert(
        *,
        name: str,
        menu_type: int,
        order: int,
        permission: str | None,
        icon: str | None,
        route_name: str | None,
        route_path: str | None,
        component_path: str | None,
        redirect: str | None,
        title: str,
        description: str,
        parent_id: Any,
        guard: Any,
    ) -> None:
        values = {
            "uuid": literal(uuid.uuid4().hex),
            "is_deleted": literal(False),
            "created_time": func.current_timestamp(),
            "updated_time": func.current_timestamp(),
            "name": literal(name),
            "type": literal(menu_type),
            "order": literal(order),
            "permission": literal(permission),
            "icon": literal(icon),
            "route_name": literal(route_name),
            "route_path": literal(route_path),
            "component_path": literal(component_path),
            "redirect": literal(redirect),
            "title": literal(title),
            "hidden": literal(False),
            "keep_alive": literal(True),
            "always_show": literal(False),
            "affix": literal(False),
            "is_iframe": literal(False),
            "is_hide_tab": literal(False),
            "show_badge": literal(False),
            "scope": literal("web"),
            "status": literal(0),
            "description": literal(description),
            "parent_id": parent_id,
        }
        columns = [table.c[field] for field in _INSERT_FIELDS]
        select_list = [values[field] for field in _INSERT_FIELDS]
        select_stmt = select(*select_list).where(~exists(select(literal(1)).where(guard)))
        statements.append(insert(table).from_select(columns, select_stmt))

    # 1) 模块目录（与 _catalog_menu_dir_key 一致：name=module_name）
    _append_insert(
        name=module_name,
        menu_type=1,
        order=9999,
        permission=None,
        icon="menu",
        route_name=CamelCaseUtil.snake_to_camel(f"{route_first}_{module_name}"),
        route_path=f"/{route_first}",
        component_path=None,
        redirect=f"/{route_first}/{module_name}",
        title=module_name,
        description="模块目录（代码生成）",
        parent_id=literal(parent_catalog_id, Integer) if parent_catalog_id is not None else literal(None),
        guard=dir_guard,
    )

    # 2) 功能菜单
    _append_insert(
        name=function_name,
        menu_type=2,
        order=9999,
        permission=f"{permission_prefix}:query",
        icon="menu",
        route_name=CamelCaseUtil.snake_to_camel(module_name),
        route_path=f"/{route_first}/{module_name}",
        component_path=f"{package_name}/{module_name}/index",
        redirect=None,
        title=function_name,
        description=f"{function_name}功能菜单",
        parent_id=dir_id,
        guard=menu_guard,
    )

    # 3) 按钮权限
    for index, (label, action) in enumerate(_BUTTONS, start=1):
        button_name = f"{function_name}{label}"
        button_guard = _group_and(
            [
                table.c.type == literal(3),
                table.c.is_deleted == literal(False),
                table.c.parent_id == menu_id,
                table.c.permission == literal(f"{permission_prefix}:{action}"),
            ]
        )
        _append_insert(
            name=button_name,
            menu_type=3,
            order=index,
            permission=f"{permission_prefix}:{action}",
            icon=None,
            route_name=None,
            route_path=None,
            component_path=None,
            redirect=None,
            title=button_name,
            description=f"{function_name}功能按钮",
            parent_id=menu_id,
            guard=button_guard,
        )

    dialect_key = (database_type or settings.DATABASE_TYPE or "mysql").lower()
    dialect = _DIALECTS.get(dialect_key, _DIALECTS["mysql"])
    compiled = [
        str(stmt.compile(dialect=dialect, compile_kwargs={"literal_binds": True})).strip()
        for stmt in statements
    ]
    header = [
        "-- FastapiAdmin 代码生成菜单初始化 SQL",
        f"-- 数据库方言：{dialect_key}；模块：{module_name}；功能：{function_name}",
        "-- 每条 INSERT 均带 NOT EXISTS 判断，可重复执行；父级通过子查询按 name/type/parent 定位。",
        "-- 上级菜单若在目标库中不存在，请先调整本文件中的 parent_id 字面量（NULL 表示侧栏根目录）。",
    ]
    return "\n".join(header) + "\n\n" + "\n\n".join(f"{sql};" for sql in compiled) + "\n"
