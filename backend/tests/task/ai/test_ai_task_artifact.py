"""AI 任务结果与附件持久化服务测试。"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest

from app.core.base_schema import UploadResponseSchema
from app.modules.task.ai.chat.artifact_service import AiTaskArtifactService
from app.modules.task.ai.chat.schema import AiTaskArtifactCreateSchema


class _FakeDB:
    def __init__(self) -> None:
        self.row = None

    def add(self, row) -> None:
        self.row = row
        row.id = 1
        row.uuid = "artifact-uuid"
        row.is_deleted = False
        row.created_time = datetime.now(UTC)
        row.updated_time = datetime.now(UTC)
        row.deleted_time = None

    async def flush(self) -> None:
        return None

    async def refresh(self, _row) -> None:
        return None


def _service(monkeypatch: pytest.MonkeyPatch) -> tuple[AiTaskArtifactService, _FakeDB]:
    async def assert_task(_self, _task_type, _task_id):
        return None

    monkeypatch.setattr(AiTaskArtifactService, "_assert_task", assert_task)
    auth = SimpleNamespace(
        user=SimpleNamespace(id=7, is_superuser=False),
        permissions=[],
    )
    db = _FakeDB()
    return AiTaskArtifactService(auth, db), db


async def test_create_result_persists_content(monkeypatch: pytest.MonkeyPatch) -> None:
    svc, db = _service(monkeypatch)
    out = await svc.create_result(
        AiTaskArtifactCreateSchema(
            task_type="chat",
            task_id="session-1",
            task_title="任务",
            name="任务-结果.md",
            format="markdown",
            content="# 结果\n\n内容",
        )
    )

    assert out.kind == "result"
    assert out.task_type == "chat"
    assert out.task_id == "session-1"
    assert out.name == "任务-结果.md"
    assert out.content == "# 结果\n\n内容"
    assert out.created_id == 7
    assert db.row is not None


async def test_create_attachment_uses_existing_upload(monkeypatch: pytest.MonkeyPatch) -> None:
    svc, db = _service(monkeypatch)

    async def fake_upload(**_kwargs):
        return UploadResponseSchema(
            file_path="/tmp/upload/file/2027/01/08/a.txt",
            file_name="safe.txt",
            origin_name="原始附件.txt",
            file_url="https://example.test/static/upload/file/a.txt",
        )

    from app.modules.task.ai.chat import artifact_service

    monkeypatch.setattr(artifact_service.FileService, "upload_service", fake_upload)
    file = SimpleNamespace(filename="原始附件.txt", size=12)

    out = await svc.create_attachment(
        task_type="workflow",
        task_id="9",
        task_title="巡检",
        file=file,
        base_url="https://example.test/",
    )

    assert out.kind == "attachment"
    assert out.name == "原始附件.txt"
    assert out.file_name == "safe.txt"
    assert out.file_url == "https://example.test/static/upload/file/a.txt"
    assert out.file_size == 12
    assert db.row is not None
