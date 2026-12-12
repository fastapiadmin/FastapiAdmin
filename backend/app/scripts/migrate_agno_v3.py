"""Agno v2 → v3 数据迁移入口。

执行前必须：
1. 备份 Agno 业务库（session/runs/eval/memory 等）；
2. 停止应用写入；
3. 在预发环境先演练。

本脚本不做备份、不做 destructive cleanup；迁移完成后旧 runs 列仍保留。
"""

from __future__ import annotations

import asyncio

from agno.db.migrations.manager import MigrationManager

from app.modules.task.ai.chat.crud import _get_agno_db


async def main() -> None:
    db = _get_agno_db()
    result = await MigrationManager(db).up()
    print("Agno v3 migration result:", result)


if __name__ == "__main__":
    asyncio.run(main())
