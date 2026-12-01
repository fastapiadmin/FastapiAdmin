"""一次性迁移：把旧字符串 IP 黑白名单转换为结构化条目。

旧格式：["1.2.3.4"]
新格式：[{"value":"1.2.3.4","type":"ip","remark":"历史数据迁移","enabled":true}]

迁移不会在运行时做兼容解析；部署新版本前显式执行：
    python -m app.scripts.migrate_access_lists
"""

import asyncio
import json

from sqlalchemy import select

from app.core.database import async_db_session
from app.modules.system.params.access_list import dump_access_list, parse_access_list
from app.modules.system.params.model import ParamsModel


async def main() -> None:
    changed = 0
    async with async_db_session() as db:
        rows = (
            await db.execute(
                select(ParamsModel).where(ParamsModel.config_key.in_(["ip_white_list", "ip_black_list"]))
            )
        ).scalars().all()
        for row in rows:
            try:
                payload = json.loads(row.config_value or "[]")
            except json.JSONDecodeError:
                raise SystemExit(f"{row.config_key}: 不是合法 JSON，拒绝迁移")
            if not isinstance(payload, list):
                raise SystemExit(f"{row.config_key}: 不是数组，拒绝迁移")
            if any(isinstance(item, dict) for item in payload):
                # 已迁移或已是结构化数据，用领域模型再验证一次
                parse_access_list(row.config_value)
                continue
            if any(not isinstance(item, str) for item in payload):
                raise SystemExit(f"{row.config_key}: 含未知类型，拒绝迁移")
            entries = parse_access_list(
                json.dumps(
                    [
                        {"value": value, "type": "ip", "remark": "历史数据迁移", "enabled": True}
                        for value in payload
                    ]
                )
            )
            row.config_value = dump_access_list(entries)
            changed += 1
        await db.commit()
    print(f"迁移完成，更新 {changed} 条访问控制配置；请重启或重新加载参数缓存")


if __name__ == "__main__":
    asyncio.run(main())
