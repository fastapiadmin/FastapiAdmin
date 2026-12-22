"""统一权限按钮命名并清理重复按钮

Revision ID: a9b0c1d2e3f4
Revises: f8a9b0c1d2e3
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import context, op

from app.scripts.menu_permissions import normalize_name, should_delete

revision: str = "a9b0c1d2e3f4"
down_revision: str | None = "f8a9b0c1d2e3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    if context.is_offline_mode():
        return
    bind = op.get_bind()
    meta = sa.MetaData()
    menu = sa.Table("sys_menu", meta, autoload_with=bind)
    rows = bind.execute(
        sa.text(
            "select b.id,b.name,b.permission,p.name parent_name,p.route_path "
            "from sys_menu b join sys_menu p on p.id=b.parent_id "
            "where b.type=3 and b.is_deleted=false"
        )
    ).mappings().all()
    delete_ids = []
    for row in rows:
        if should_delete(row["route_path"], row["permission"], row["name"]):
            delete_ids.append(int(row["id"]))
            continue
        permission = row["permission"]
        if row["route_path"] == "ai/memory":
            if permission == "module_task:ai:chat:query":
                permission = "module_task:ai:memory:query"
            elif permission == "module_task:ai:chat:delete":
                permission = "module_task:ai:memory:delete"
        new_name = normalize_name(row["parent_name"], row["route_path"], permission, row["name"])
        bind.execute(
            menu.update().where(menu.c.id == int(row["id"])).values(name=new_name, permission=permission)
        )
    for menu_id in delete_ids:
        bind.execute(sa.text("DELETE FROM sys_role_menus WHERE menu_id=:id"), {"id": menu_id})
        bind.execute(sa.text("DELETE FROM sys_menu WHERE id=:id"), {"id": menu_id})
    # 已拥有 AI 会话记录页面的角色，补齐独立记忆权限按钮。
    memory_id = bind.execute(sa.text("SELECT id FROM sys_menu WHERE route_name='Memory' LIMIT 1")).scalar()
    if memory_id:
        button_ids = [
            int(row[0])
            for row in bind.execute(
                sa.text("SELECT id FROM sys_menu WHERE parent_id=:m AND type=3 AND is_deleted=false"),
                {"m": int(memory_id)},
            ).all()
        ]
        roles = [int(row[0]) for row in bind.execute(
            sa.text("SELECT role_id FROM sys_role_menus WHERE menu_id=:m"), {"m": int(memory_id)}
        ).all()]
        for role_id in roles:
            for button_id in button_ids:
                bind.execute(
                    sa.text(
                        "INSERT INTO sys_role_menus (role_id,menu_id) SELECT :r,:b WHERE NOT EXISTS "
                        "(SELECT 1 FROM sys_role_menus WHERE role_id=:r AND menu_id=:b)"
                    ),
                    {"r": role_id, "b": button_id},
                )


def downgrade() -> None:
    pass
