"""HITL 待确认跟进列表。"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.modules.task.ai.ops.followup import list_pending_followups


class _Redis:
    def __init__(self) -> None:
        self.data: dict[str, str] = {}

    async def get(self, key: str):
        return self.data.get(key)

    async def scan_iter(self, match: str = "*", count: int = 50):
        for key in list(self.data):
            yield key


def _auth(user_id: int = 1):
    return SimpleNamespace(user=SimpleNamespace(id=user_id), permissions=["module_task:ai:chat:create"])


@pytest.mark.asyncio
async def test_pending_followups_are_user_scoped() -> None:
    redis = _Redis()
    payload = {
        "user_id": "1",
        "session_id": "s1",
        "run_id": "run-1",
        "digest": {"summary": "磁盘告警", "anomalies": ["磁盘 90%"], "actions": ["清理"], "risk": "high"},
    }
    redis.data["ai:ops:followup:run-1"] = json.dumps(payload)
    redis.data["ai:ops:followup:run-2"] = json.dumps({**payload, "user_id": "2", "run_id": "run-2"})

    pending = await list_pending_followups(_auth(1), redis)
    assert len(pending) == 1
    assert pending[0]["run_id"] == "run-1"
    assert pending[0]["summary"] == "磁盘告警"
    assert pending[0]["risk"] == "high"
