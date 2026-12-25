"""下载 ZIP 附带 menu.sql 的 SQL 生成测试。"""

from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy.dialects import sqlite
from sqlalchemy.schema import CreateTable

from app.modules.generator.gencode.menu_sql import _BUTTONS, build_menu_sql
from app.modules.generator.gencode.schema import GenTableOutSchema
from app.modules.system.menu.model import MenuModel


def _table(**overrides: object) -> GenTableOutSchema:
    data: dict[str, object] = {
        "id": 1,
        "table_name": "demo",
        "package_name": "demo",
        "module_name": "demo",
        "function_name": "演示",
        "business_name": "业务备注",
    }
    data.update(overrides)
    return GenTableOutSchema(**data)


def test_menu_sql_has_directory_function_and_nine_buttons() -> None:
    sql = build_menu_sql(_table(), "mysql")
    assert sql is not None
    # 1 个模块目录 + 1 个功能菜单 + 9 个按钮权限
    assert sql.count("INSERT INTO sys_menu") == 11
    # 未填 module_ 前缀时自动补全；包名→路由 / 权限规则与 generate_code 一致
    assert "/module_demo/demo" in sql
    assert "module_demo:demo:query" in sql
    for label, action in _BUTTONS:
        assert f"module_demo:demo:{action}" in sql
        assert f"演示{label}" in sql
    # 业务名只是备注，不参与生成内容
    assert "业务备注" not in sql
    # 幂等守卫：每条 INSERT 都带 NOT EXISTS
    assert sql.count("NOT (EXISTS") == 11
    assert sql.count("WHERE") >= 11


def test_menu_sql_root_parent_uses_is_null_and_selected_parent_uses_literal() -> None:
    root_sql = build_menu_sql(_table(parent_menu_id=None), "mysql")
    assert root_sql is not None
    assert "sys_menu.parent_id IS NULL" in root_sql

    child_sql = build_menu_sql(_table(parent_menu_id=7), "mysql")
    assert child_sql is not None
    assert "sys_menu.parent_id = 7" in child_sql
    assert "sys_menu.parent_id IS NULL" not in child_sql


def test_menu_sql_compiles_per_database_dialect() -> None:
    mysql_sql = build_menu_sql(_table(), "mysql")
    postgres_sql = build_menu_sql(_table(), "postgres")
    sqlite_sql = build_menu_sql(_table(), "sqlite")
    assert mysql_sql is not None and postgres_sql is not None and sqlite_sql is not None
    assert "`order`" in mysql_sql
    assert '"order"' in postgres_sql
    assert '"order"' in sqlite_sql
    assert "INSERT INTO sys_menu" in sqlite_sql


@pytest.mark.parametrize(
    ("field", "value"),
    [("package_name", None), ("module_name", None), ("function_name", None), ("module_name", "  ")],
)
def test_menu_sql_returns_none_without_required_fields(field: str, value: object) -> None:
    assert build_menu_sql(_table(**{field: value})) is None


def test_menu_sql_executes_and_is_idempotent_on_real_sqlite_table() -> None:
    """在真实表结构上执行两次：11 条菜单/按钮落库且第二次不再重复。"""
    sql = build_menu_sql(_table(), "sqlite")
    assert sql is not None
    connection = sqlite3.connect(":memory:")
    connection.execute("PRAGMA foreign_keys=ON")
    connection.execute(str(CreateTable(MenuModel.__table__).compile(dialect=sqlite.dialect())))
    connection.executescript(sql)
    connection.executescript(sql)
    assert connection.execute("SELECT COUNT(*) FROM sys_menu").fetchone() == (11,)
    function_id, directory_id = connection.execute(
        "SELECT id, parent_id FROM sys_menu WHERE type = 2"
    ).fetchone()
    assert connection.execute("SELECT parent_id FROM sys_menu WHERE id = ?", (directory_id,)).fetchone() == (None,)
    assert connection.execute("SELECT parent_id FROM sys_menu WHERE id = ?", (function_id,)).fetchone() == (directory_id,)
    assert connection.execute("SELECT COUNT(*) FROM sys_menu WHERE type = 3 AND parent_id = ?", (function_id,)).fetchone() == (9,)
    connection.close()
