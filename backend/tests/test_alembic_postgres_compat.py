"""Alembic 迁移脚本不得使用仅 MySQL 支持的 SQL 写法。"""

from __future__ import annotations

import ast
import re

from app.config.path_conf import ALEMBIC_VERSION_DIR

_BOOL_COLUMNS = (
    "is_deleted",
    "hidden",
    "keep_alive",
    "always_show",
    "affix",
    "is_iframe",
    "is_hide_tab",
    "show_badge",
)
_NUMERIC_BOOL_ASSIGNMENT = re.compile(
    rf"\b(?:{'|'.join(_BOOL_COLUMNS)})(?:\s*=\s*|\s*==\s*|\":\s*)[01]\b"
)
_MYSQL_BACKTICK_IDENTIFIER = re.compile(r"`[A-Za-z_][A-Za-z0-9_]*`")


def _docstring_values(tree: ast.Module) -> set[int]:
    docstrings: set[int] = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
                docstrings.add(id(node.body[0].value))
    return docstrings


def test_migrations_avoid_mysql_only_sql() -> None:
    failures: list[str] = []
    for path in sorted(ALEMBIC_VERSION_DIR.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        docstrings = _docstring_values(tree)

        for node in ast.walk(tree):
            if (
                isinstance(node, ast.Constant)
                and isinstance(node.value, str)
                and id(node) not in docstrings
                and _MYSQL_BACKTICK_IDENTIFIER.search(node.value)
            ):
                failures.append(f"{path.name}:{node.lineno} 含 MySQL 反引号标识符")

        for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
            if _NUMERIC_BOOL_ASSIGNMENT.search(line):
                failures.append(f"{path.name}:{line_number} 布尔列使用数字字面量")

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for keyword in node.keywords:
                if (
                    keyword.arg in _BOOL_COLUMNS
                    and isinstance(keyword.value, ast.Constant)
                    and type(keyword.value.value) is int
                ):
                    failures.append(f"{path.name}:{node.lineno} 布尔参数 {keyword.arg} 使用数字字面量")

    assert not failures, "\n".join(failures)
