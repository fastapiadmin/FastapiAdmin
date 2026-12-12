"""字典类型/字典数据按钮名称区分

Revision ID: b0c1d2e3f4a5
Revises: a9b0c1d2e3f4
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

revision: str = "b0c1d2e3f4a5"
down_revision: str | None = "a9b0c1d2e3f4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    bind.execute(
        sa.text(
            "UPDATE sys_menu SET name=REPLACE(name,'字典管理','字典类型') "
            "WHERE type=3 AND permission LIKE 'module_system:dict_type:%%' AND name LIKE '%%字典管理%%'"
        )
    )
    bind.execute(
        sa.text(
            "UPDATE sys_menu SET name=REPLACE(name,'字典管理','字典数据') "
            "WHERE type=3 AND permission LIKE 'module_system:dict_data:%%' AND name LIKE '%%字典管理%%'"
        )
    )


def downgrade() -> None:
    pass
