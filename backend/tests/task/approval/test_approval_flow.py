"""审批中心：提交、权限隔离、通过、驳回、撤回的状态流转。"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.database import async_db_session
from app.modules.system.role.model import RoleModel

BASE = "/task/approval"


def _login(client: TestClient, username: str, password: str) -> tuple[dict[str, str], int]:
    resp = client.post("/system/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    payload = resp.json()["data"]
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user_info"]["id"]


async def _role_id(code: str) -> int:
    async with async_db_session() as db:
        return int(await db.scalar(select(RoleModel.id).where(RoleModel.code == code)))


async def _create_approval_role() -> int:
    async with async_db_session() as db:
        role = RoleModel(
            name="审批中心临时角色",
            code="APPROVAL_FLOW_TMP",
            order=99,
            status=0,
            data_scope=1,
            description="审批中心测试用",
        )
        db.add(role)
        await db.commit()
        await db.refresh(role)
        return int(role.id)


def _submit(client: TestClient, headers: dict[str, str], role_id: int, reason: str = "申请权限") -> int:
    resp = client.post(
        f"{BASE}/create",
        headers=headers,
        json={
            "template_code": "permission_change",
            "payload": {"role_ids": [role_id], "reason": reason},
        },
    )
    assert resp.status_code == 200, resp.text
    return int(resp.json()["data"]["id"])


def _ids(resp) -> list[int]:
    assert resp.status_code == 200, resp.text
    return [int(item["id"]) for item in resp.json()["data"]["items"]]


def test_submit_and_scope_pending_lists(test_client: TestClient) -> None:
    user_headers, _ = _login(test_client, "user", "123456")
    admin_headers, _ = _login(test_client, "admin", "admin123")
    role_id = test_client.portal.call(_role_id, "USER")

    request_id = _submit(test_client, user_headers, role_id, "提交归属测试")

    assert request_id in _ids(
        test_client.get(f"{BASE}/my", headers=user_headers, params={"page_no": 1, "page_size": 100})
    )
    assert request_id not in _ids(
        test_client.get(f"{BASE}/my", headers=admin_headers, params={"page_no": 1, "page_size": 100})
    )
    assert request_id in _ids(
        test_client.get(f"{BASE}/pending", headers=admin_headers, params={"page_no": 1, "page_size": 100})
    )
    assert request_id not in _ids(
        test_client.get(f"{BASE}/pending", headers=user_headers, params={"page_no": 1, "page_size": 100})
    )

    detail = test_client.get(f"{BASE}/detail/{request_id}", headers=user_headers)
    assert detail.status_code == 200, detail.text
    body = detail.json()["data"]
    assert body["status"] == "pending"
    assert body["total_steps"] == 1
    assert len(body["steps"]) == 1
    assert body["steps"][0]["step_no"] == 1
    assert "events" in body

    all_for_user = test_client.get(f"{BASE}/all", headers=user_headers)
    assert all_for_user.status_code == 403
    assert test_client.get(f"{BASE}/all", headers=admin_headers).status_code == 200
    assert isinstance(test_client.get(f"{BASE}/count", headers=admin_headers).json()["data"]["pending"], int)


def test_approve_permissions_duplicate_and_final_state(test_client: TestClient) -> None:
    user_headers, _ = _login(test_client, "user", "123456")
    admin_headers, _ = _login(test_client, "admin", "admin123")
    role_id = test_client.portal.call(_create_approval_role)

    request_id = _submit(test_client, user_headers, role_id, "审批测试")

    # 申请人不是当前审批候选；自审应被拒绝
    self_approve = test_client.post(f"{BASE}/approve/{request_id}", headers=user_headers, json={})
    assert self_approve.status_code == 403, self_approve.text

    approved = test_client.post(f"{BASE}/approve/{request_id}", headers=admin_headers, json={"comment": "同意"})
    assert approved.status_code == 200, approved.text
    detail = test_client.get(f"{BASE}/detail/{request_id}", headers=user_headers).json()["data"]
    assert detail["status"] == "approved", detail.get("result")
    assert detail["steps"][0]["status"] == "approved"
    assert detail["steps"][0]["handler_id"]
    assert any(event["event"] == "approved" for event in detail["events"])
    assert any(event["event"] == "executed" for event in detail["events"])

    # 已进入执行态后再审核或驳回都必须失败（409）
    again = test_client.post(f"{BASE}/approve/{request_id}", headers=admin_headers, json={})
    assert again.status_code == 409, again.text
    late_reject = test_client.post(
        f"{BASE}/reject/{request_id}", headers=admin_headers, json={"comment": "太晚了"}
    )
    assert late_reject.status_code == 409, late_reject.text


def test_reject_cancel_and_ownership(test_client: TestClient) -> None:
    user_headers, _ = _login(test_client, "user", "123456")
    admin_headers, _ = _login(test_client, "admin", "admin123")
    role_id = test_client.portal.call(_role_id, "USER")

    # 驳回必须有意见；候选人之外不能撤回
    reject_id = _submit(test_client, user_headers, role_id, "驳回测试")
    no_comment = test_client.post(f"{BASE}/reject/{reject_id}", headers=admin_headers, json={})
    assert no_comment.status_code in (400, 422), no_comment.text
    not_owner = test_client.post(f"{BASE}/cancel/{reject_id}", headers=admin_headers)
    assert not_owner.status_code == 403, not_owner.text
    rejected = test_client.post(f"{BASE}/reject/{reject_id}", headers=admin_headers, json={"comment": "资料不全"})
    assert rejected.status_code == 200, rejected.text
    detail = test_client.get(f"{BASE}/detail/{reject_id}", headers=user_headers).json()["data"]
    assert detail["status"] == "rejected"
    assert detail["steps"][0]["status"] == "rejected"
    assert detail["steps"][0]["comment"] == "资料不全"

    # 申请人撤回后不能再审批
    cancel_id = _submit(test_client, user_headers, role_id, "撤回测试")
    cancelled = test_client.post(f"{BASE}/cancel/{cancel_id}", headers=user_headers)
    assert cancelled.status_code == 200, cancelled.text
    assert test_client.get(f"{BASE}/detail/{cancel_id}", headers=user_headers).json()["data"]["status"] == "cancelled"
    after_cancel = test_client.post(f"{BASE}/approve/{cancel_id}", headers=admin_headers, json={})
    assert after_cancel.status_code == 409, after_cancel.text
