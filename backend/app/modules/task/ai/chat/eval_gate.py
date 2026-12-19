"""AI 评测基线与发布门禁。

固定用例在 ``golden_cases.json`` 中维护，通过 Agno Eval Suite 原生运行器
（``run_native_suite``）评测；``main.py eval-gate`` 在通过率低于阈值时以
非零退出码结束，作为发布前的回归门禁。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

GOLDEN_FILE = Path(__file__).with_name("golden_cases.json")
DEFAULT_GATE_NAME = "AI 评测基线"


def load_golden_cases(limit: int = 0) -> list[dict[str, str]]:
    """读取并校验基线用例；``limit`` 大于 0 时只取前 N 条。"""
    raw = json.loads(GOLDEN_FILE.read_text(encoding="utf-8"))
    items = raw.get("cases") if isinstance(raw, dict) else None
    if not isinstance(items, list) or not items:
        raise ValueError("评测基线文件缺少 cases")

    cases: list[dict[str, str]] = []
    seen: set[str] = set()
    for index, item in enumerate(items):
        if not isinstance(item, dict):
            raise ValueError(f"第 {index + 1} 条用例格式非法")
        case_id = str(item.get("id") or f"case-{index + 1}").strip()
        query = str(item.get("input") or "").strip()
        criteria = str(item.get("criteria") or "").strip()
        if not query or not criteria:
            raise ValueError(f"用例 {case_id} 缺少 input 或 criteria")
        if case_id in seen:
            raise ValueError(f"用例 id 重复: {case_id}")
        seen.add(case_id)
        cases.append(
            {
                "id": case_id,
                "tag": str(item.get("tag") or "general").strip() or "general",
                "input": query,
                "criteria": criteria,
            }
        )

    if limit and limit > 0:
        cases = cases[:limit]
    return cases


def gate_exit_code(result: dict[str, Any]) -> int:
    """门禁退出码：通过为 0，未通过为 1。"""
    return 0 if result.get("gate_passed") else 1


async def run_golden_gate(
    auth: Any,
    redis: Any,
    team_code: str = "",
    min_pass_rate: float = 0.8,
    limit: int = 0,
) -> dict[str, Any]:
    """用 Agno Eval Suite 跑固定基线，返回含 pass_rate / gate_passed 的结果。"""
    from app.modules.task.ai.chat.evaluation import run_native_suite

    cases = load_golden_cases(limit)
    payload = [
        {"input": item["input"], "criteria": item["criteria"], "expected_tool_calls": []}
        for item in cases
    ]
    return await run_native_suite(
        auth, redis, DEFAULT_GATE_NAME, payload, team_code, min_pass_rate
    )


async def run_gate_cli(
    username: str = "super",
    team_code: str = "",
    min_pass_rate: float = 0.8,
    limit: int = 0,
) -> int:
    """命令行入口：按用户名构造授权上下文，跑基线并返回退出码。"""
    from redis.asyncio import Redis
    from sqlalchemy import select

    from app.config.setting import settings
    from app.core.base_schema import AuthSchema, CoreUserSchema
    from app.core.database import async_db_session
    from app.modules.system.user.model import UserModel

    async with async_db_session() as db:
        user = (
            await db.execute(
                select(UserModel).where(
                    UserModel.username == username, UserModel.is_deleted.is_(False)
                )
            )
        ).scalar_one_or_none()
    if user is None:
        print(json.dumps({"success": False, "message": f"用户不存在: {username}"}, ensure_ascii=False))
        return 2

    auth = AuthSchema(
        user=CoreUserSchema(
            id=user.id,
            username=user.username,
            name=user.name,
            dept_id=user.dept_id,
            is_superuser=user.is_superuser,
        )
    )
    redis = Redis.from_url(
        url=settings.REDIS_URI,
        encoding="utf-8",
        decode_responses=True,
        health_check_interval=settings.REDIS_HEALTH_CHECK_INTERVAL,
        max_connections=settings.POOL_SIZE,
        socket_timeout=settings.POOL_TIMEOUT,
    )
    try:
        result = await run_golden_gate(
            auth, redis, team_code=team_code, min_pass_rate=min_pass_rate, limit=limit
        )
    except Exception as exc:  # 环境/模型异常也要给出明确失败信号，不能假装通过
        print(json.dumps({"success": False, "message": f"评测失败: {exc}"}, ensure_ascii=False))
        return 2
    finally:
        await redis.close()

    summary = {
        "name": result.get("name") or DEFAULT_GATE_NAME,
        "total": result.get("total"),
        "passed": result.get("passed"),
        "pass_rate": result.get("pass_rate"),
        "min_pass_rate": result.get("min_pass_rate", min_pass_rate),
        "gate_passed": bool(result.get("gate_passed")),
        "eval_id": result.get("eval_id"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return gate_exit_code(result)
