"""站内消息实时信号：区分新消息与阅读状态变化，供前端提示音使用。"""

from __future__ import annotations

from unittest.mock import AsyncMock, call

import pytest

from app.modules.system.message import service as message_service
from app.modules.system.message.service import MessageService, _push_unread_changed


class _FakeSession:
    def __init__(self) -> None:
        self.added: list[object] = []

    def add_all(self, rows: list[object]) -> None:
        self.added.extend(rows)

    async def flush(self) -> None:
        pass


async def test_push_unread_changed_marks_new_message_only(monkeypatch: pytest.MonkeyPatch) -> None:
    sender = AsyncMock()
    monkeypatch.setattr(message_service.message_stream_manager, "send_to_user", sender)

    await _push_unread_changed(7, 4)
    await _push_unread_changed(7, 5, created=True)

    assert sender.await_args_list == [
        call(7, {"type": "message_update", "data": {"unread": 4}}),
        call(7, {"type": "message_update", "data": {"unread": 5, "created": True}}),
    ]


async def test_create_messages_pushes_created_signal_for_each_recipient(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = _FakeSession()
    monkeypatch.setattr(MessageService, "unread_count_for", AsyncMock(return_value=3))
    push = AsyncMock()
    monkeypatch.setattr(message_service, "_push_unread_changed", push)

    created = await MessageService.create_messages(session, [2, 1, 2], title="新消息")

    assert created == 2
    assert len(session.added) == 2
    assert push.await_args_list == [call(1, 3, created=True), call(2, 3, created=True)]
