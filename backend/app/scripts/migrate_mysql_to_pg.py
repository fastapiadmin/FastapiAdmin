"""MySQL → PostgreSQL 数据迁移（一次性/可重复演练）。

用法：
  SOURCE_MYSQL_URL='mysql+pymysql://user:pass@host:3306/db' \
  TARGET_PG_URL='postgresql+psycopg://user:pass@host:5432/db' \
  python -m app.scripts.migrate_mysql_to_pg

目标库必须已经由应用建好 schema。脚本按 PostgreSQL 外键拓扑顺序复制，
跳过迁移版本、旧表备份和 APScheduler 表。生产切换前请先备份源库。
"""

from __future__ import annotations

import json
import os
import sys
from typing import Any

import sqlalchemy as sa
from psycopg.types.json import Jsonb
from sqlalchemy import Boolean, Date, DateTime, Integer, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB

SKIP_TABLES = {
    "alembic_version",
    "apscheduler_jobs",
    "sys_menu_bak_20261025",
    "agno_culture",
    "agno_metrics",
    "agno_schema_versions",
}


def _url(name: str) -> str:
    value = os.getenv(name, "").strip()
    if not value:
        raise SystemExit(f"缺少环境变量 {name}")
    return value


def _quote(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _mysql_quote(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _table_names(engine: sa.Engine) -> list[str]:
    return [name for name in sa.inspect(engine).get_table_names() if name not in SKIP_TABLES]


def _copy_order(engine: sa.Engine, tables: list[str]) -> list[str]:
    """按外键依赖排序；同表自引用不参与拓扑。"""
    deps: dict[str, set[str]] = {name: set() for name in tables}
    for name in tables:
        for fk in sa.inspect(engine).get_foreign_keys(name):
            parent = fk.get("referred_table")
            if parent in deps and parent != name:
                deps[name].add(parent)
    ordered: list[str] = []
    pending = set(tables)
    while pending:
        ready = sorted(name for name in pending if not (deps[name] & pending))
        if not ready:
            raise RuntimeError(f"外键存在环，无法排序：{sorted(pending)}")
        ordered.extend(ready)
        pending.difference_update(ready)
    return ordered


def _convert(value: Any, column: sa.Column) -> Any:
    if value is None:
        return None
    if isinstance(column.type, Boolean):
        return bool(value)
    if isinstance(column.type, JSONB):
        if isinstance(value, bytes):
            value = json.loads(value.decode("utf-8"))
        elif isinstance(value, str):
            try:
                value = json.loads(value)
            except (TypeError, ValueError):
                pass
        return Jsonb(value)
    if isinstance(column.type, sa.JSON):
        if isinstance(value, bytes):
            value = value.decode("utf-8")
        return json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    if isinstance(column.type, Text) and isinstance(value, bytes):
        return value.decode("utf-8")
    if isinstance(column.type, (Integer, Numeric)) and isinstance(value, str) and value.strip():
        try:
            return int(value) if isinstance(column.type, Integer) else float(value)
        except ValueError:
            return value
    if isinstance(column.type, (DateTime, Date)) and isinstance(value, str):
        return value
    return value


def _foreign_keys(conn: sa.Connection) -> list[tuple[str, str, str]]:
    rows = conn.execute(
        sa.text(
            "SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid) "
            "FROM pg_constraint WHERE contype = 'f' ORDER BY conrelid::regclass::text, conname"
        )
    ).all()
    return [(str(table), str(name), str(definition)) for table, name, definition in rows]


def main() -> None:
    source = sa.create_engine(_url("SOURCE_MYSQL_URL"), pool_pre_ping=True)
    target = sa.create_engine(_url("TARGET_PG_URL"), pool_pre_ping=True)
    source_tables = set(sa.inspect(source).get_table_names())
    target_tables = set(_table_names(target))
    copy_tables = sorted(source_tables & target_tables)
    only = {name.strip() for name in os.getenv("ONLY_TABLES", "").split(",") if name.strip()}
    if only:
        copy_tables = [name for name in copy_tables if name in only]
    skipped = sorted((source_tables - target_tables) - SKIP_TABLES)
    if skipped:
        print(f"跳过源库中存在但目标库没有的表：{', '.join(skipped)}")

    try:
        order = _copy_order(target, copy_tables)
    except RuntimeError:
        # 外键会在复制事务内临时移除，存在环时允许按表名顺序复制。
        order = sorted(copy_tables)
    # 必须在开启写事务前完成反射；事务内反射会等待自己持有的表锁。
    target_metadata = sa.MetaData()
    target_tables = {
        name: sa.Table(name, target_metadata, autoload_with=target) for name in order
    }
    total_by_table: dict[str, tuple[int, int]] = {}
    with source.connect() as src, target.begin() as dst:
        foreign_keys = _foreign_keys(dst)
        for table, name, _definition in foreign_keys:
            dst.execute(sa.text(f"ALTER TABLE {_quote(table)} DROP CONSTRAINT {_quote(name)}"))
        print(f"临时移除外键：{len(foreign_keys)} 个")
        if os.getenv("REPLACE_TARGET", "").lower() == "true":
            tables_sql = ", ".join(_quote(name) for name in order)
            dst.execute(sa.text(f"TRUNCATE TABLE {tables_sql} CASCADE"))
            print(f"已清空目标表：{len(order)} 张")

        for name in order:
            source_rows = src.execute(sa.text(f"SELECT * FROM {_mysql_quote(name)}")).mappings().all()
            if not source_rows:
                total_by_table[name] = (0, 0)
                continue
            target_table = target_tables[name]
            source_columns = set(source_rows[0].keys())
            target_columns = [col for col in target_table.columns if col.name in source_columns]
            columns_sql = ", ".join(_quote(col.name) for col in target_columns)
            placeholders = ", ".join(f":{col.name}" for col in target_columns)
            statement = sa.text(
                f"INSERT INTO {_quote(name)} ({columns_sql}) VALUES ({placeholders})"
            )
            rows = [
                {col.name: _convert(row[col.name], col) for col in target_columns}
                for row in source_rows
            ]
            # 自引用表按 id 升序，尽量保证父节点先插入。
            if any(col.name == "parent_id" for col in target_columns):
                rows.sort(key=lambda item: (item.get("parent_id") is not None, item.get("parent_id") or 0, item.get("id") or 0))
            dst.execute(statement, rows)
            total_by_table[name] = (len(rows), len(rows))
            print(f"复制 {name}: {len(rows)}")

        # 重置 PostgreSQL 自增序列，避免切换后主键冲突。
        for name in order:
            table = target_tables[name]
            id_col = table.columns.get("id")
            if id_col is None:
                continue
            try:
                seq = dst.execute(
                    sa.text("SELECT pg_get_serial_sequence(:table, 'id')"),
                    {"table": f"public.{name}"},
                ).scalar()
                if seq:
                    dst.execute(
                        sa.text(
                            f"SELECT setval('{seq}', COALESCE((SELECT max(id) FROM {_quote(name)}), 1), "
                            f"(SELECT max(id) FROM {_quote(name)}) IS NOT NULL)"
                        )
                    )
            except Exception as exc:  # noqa: BLE001
                print(f"序列重置跳过 {name}: {exc}", file=sys.stderr)

        for table, name, definition in foreign_keys:
            dst.execute(
                sa.text(
                    f"ALTER TABLE {_quote(table)} ADD CONSTRAINT {_quote(name)} {definition}"
                )
            )
        print(f"恢复外键：{len(foreign_keys)} 个")

    # 行数校验
    with source.connect() as src, target.connect() as dst:
        failures = []
        for name in order:
            source_count = src.execute(sa.text(f"SELECT count(*) FROM {_mysql_quote(name)}")).scalar() or 0
            target_count = dst.execute(sa.text(f"SELECT count(*) FROM {_quote(name)}")).scalar() or 0
            if source_count != target_count:
                failures.append((name, source_count, target_count))
        if failures:
            raise SystemExit(f"行数校验失败：{failures}")
    print(f"迁移完成，共复制 {len(order)} 张表；行数校验通过")


if __name__ == "__main__":
    main()
