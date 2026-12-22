"""审批中心 Task 4：最终通过后的真实业务动作、下载与上线快照。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.database import async_db_session
from app.modules.monitor.online.service import OnlineService
from app.modules.system.user.model import UserModel
from app.modules.task.approval.effect import (
    ApprovalInvalidError,
    capture_publish_snapshot,
    execute_approval,
    export_file_path,
)
from app.modules.task.approval.model import ApprovalRequestModel
from app.modules.task.orchestration.model import OrchestrationModel

BASE = "/task/approval"
SYSTEM_AUTH = AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))


def _login(client: TestClient, username: str, password: str) -> tuple[dict[str, str], int]:
    resp = client.post("/system/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    payload = resp.json()["data"]
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user_info"]["id"]


def _export_request(client: TestClient, user_headers: dict[str, str]) -> int:
    resp = client.post(
        f"{BASE}/create",
        headers=user_headers,
        json={
            "template_code": "sensitive_operation",
            "payload": {"action_code": "user_export", "keyword": "user", "reason": "导出核对"},
        },
    )
    assert resp.status_code == 200, resp.text
    return int(resp.json()["data"]["id"])


def test_user_export_is_generated_only_after_approval_and_downloadable(test_client: TestClient) -> None:
    user_headers, _ = _login(test_client, "user", "123456")
    admin_headers, _ = _login(test_client, "admin", "admin123")
    request_id = _export_request(test_client, user_headers)
    path = export_file_path(request_id)
    path.unlink(missing_ok=True)

    assert test_client.get(f"{BASE}/download/{request_id}", headers=user_headers).status_code == 409

    approved = test_client.post(f"{BASE}/approve/{request_id}", headers=admin_headers, json={})
    assert approved.status_code == 200, approved.text
    data = approved.json()["data"]
    assert data["status"] == "approved", data.get("result")
    assert data["result"]["row_count"] >= 1
    assert path.is_file()

    download = test_client.get(f"{BASE}/download/{request_id}", headers=user_headers)
    assert download.status_code == 200, download.text
    assert download.headers["content-type"].startswith(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert len(download.content) > 100
    path.unlink(missing_ok=True)


def test_force_offline_effect_and_guards(test_client: TestClient, monkeypatch) -> None:
    _, admin_id = _login(test_client, "admin", "admin123")
    _, user_id = _login(test_client, "user", "123456")
    async def _lookup() -> tuple[int, int]:
        async with async_db_session() as db:
            users = {
                name: int(uid)
                for name, uid in (
                    await db.execute(select(UserModel.username, UserModel.id).where(UserModel.username.in_(["super", "user"])))
                ).all()
            }
            return users["user"], users["super"]

    user_id, super_id = test_client.portal.call(_lookup)
    calls: list[tuple[str, str | int]] = []

    async def fake_sessions(redis, target_id: int, db=None):
        calls.append(("list", target_id))
        return [{"session_id": "session-a"}, {"session_id": "session-b"}]

    async def fake_delete(redis, session_id: str) -> None:
        calls.append(("delete", session_id))

    monkeypatch.setattr(OnlineService, "get_current_user_sessions", staticmethod(fake_sessions))
    monkeypatch.setattr(OnlineService, "delete_online", staticmethod(fake_delete))

    async def _run(target_id: int, applicant_id: int = admin_id):
        async with async_db_session() as db:
            request = ApprovalRequestModel(
                template_code="sensitive_operation",
                title="强制下线测试",
                applicant_id=applicant_id,
                applicant_name="admin",
                payload={"action_code": "force_offline", "user_id": target_id, "reason": "测试"},
            )
            try:
                return await execute_approval(SYSTEM_AUTH, request, db, redis=object())
            except ApprovalInvalidError as exc:
                return str(exc)

    result = test_client.portal.call(_run, user_id)
    assert result == {"user_id": user_id, "terminated_sessions": 2}
    assert calls == [
        ("list", user_id),
        ("delete", "session-a"),
        ("delete", "session-b"),
    ]

    self_result = test_client.portal.call(_run, admin_id)
    assert isinstance(self_result, str) and "不能强制自己下线" in self_result
    super_result = test_client.portal.call(_run, super_id)
    assert isinstance(super_result, str) and "不能强制超级管理员下线" in super_result


def test_task_publish_snapshot_mismatch_is_invalid(test_client: TestClient) -> None:
    _, admin_id = _login(test_client, "admin", "admin123")

    async def _run() -> tuple[str, int, int]:
        async with async_db_session() as db:
            orchestration = OrchestrationModel(
                name="审批中心上线测试",
                graph={"nodes": [], "edges": []},
                status=1,
                rev=2,
            )
            db.add(orchestration)
            await db.commit()
            await db.refresh(orchestration)
            payload = {"target_type": "orchestration", "target_id": orchestration.id}
            snapshot = await capture_publish_snapshot(SYSTEM_AUTH, db, payload)
            orchestration.rev += 1
            await db.flush()
            request = ApprovalRequestModel(
                template_code="task_publish",
                title="上线测试",
                applicant_id=admin_id,
                applicant_name="admin",
                payload={**payload, "reason": "测试", "_snapshot": snapshot},
            )
            try:
                await execute_approval(SYSTEM_AUTH, request, db)
            except ApprovalInvalidError as exc:
                return str(exc), orchestration.id, snapshot["rev"]
            return "", orchestration.id, snapshot["rev"]

    message, _, _ = test_client.portal.call(_run)
    assert message and "已被修改" in message



VALID_GRAPH = {
    "nodes": [
        {"id": "start", "type": "start"},
        {"id": "log", "type": "handler", "data": {"handler": "orchestration.log", "params": {"message": "ok"}}},
        {"id": "end", "type": "end"},
    ],
    "edges": [
        {"id": "e1", "source": "start", "target": "log"},
        {"id": "e2", "source": "log", "target": "end"},
    ],
}


def test_task_publish_success_enables_orchestration(test_client: TestClient) -> None:
    _, admin_id = _login(test_client, "admin", "admin123")

    async def _run() -> int:
        async with async_db_session() as db:
            orchestration = OrchestrationModel(
                name="审批中心上线成功测试",
                graph=VALID_GRAPH,
                status=1,
                rev=2,
            )
            db.add(orchestration)
            await db.commit()
            await db.refresh(orchestration)
            payload = {"target_type": "orchestration", "target_id": orchestration.id}
            snapshot = await capture_publish_snapshot(SYSTEM_AUTH, db, payload)
            request = ApprovalRequestModel(
                template_code="task_publish",
                title="上线成功测试",
                applicant_id=admin_id,
                applicant_name="admin",
                payload={**payload, "reason": "测试", "_snapshot": snapshot},
            )
            await execute_approval(SYSTEM_AUTH, request, db)
            await db.refresh(orchestration)
            return int(orchestration.status)

    assert test_client.portal.call(_run) == 0


def test_retry_requires_manage_permission_only_for_failed_or_stale(test_client: TestClient) -> None:
    user_headers, _ = _login(test_client, "user", "123456")
    admin_headers, _ = _login(test_client, "admin", "admin123")
    request_id = _export_request(test_client, user_headers)

    assert test_client.post(f"{BASE}/retry/{request_id}", headers=user_headers).status_code == 403
    assert test_client.post(f"{BASE}/approve/{request_id}", headers=admin_headers, json={}).status_code == 200
    assert test_client.post(f"{BASE}/retry/{request_id}", headers=admin_headers).status_code == 409
    export_file_path(request_id).unlink(missing_ok=True)
