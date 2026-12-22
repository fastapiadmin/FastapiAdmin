"""站内消息：列表、未读、已读隔离，以及流程审批通知写入。"""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.database import async_db_session
from app.modules.system.message.model import MessageModel
from app.modules.system.message.service import MessageService
from app.modules.task.orchestration.model import OrchestrationRunModel


def _login(client: TestClient, username: str = "user", password: str = "123456") -> tuple[dict, int]:
    resp = client.post("/system/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    payload = resp.json()["data"]
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user_info"]["id"]


def _unread(client: TestClient, headers: dict) -> int:
    resp = client.get("/system/message/unread-count", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["unread"]


async def _seed_message(user_id: int, title: str, message_type: str, is_read: bool = False) -> int:
    async with async_db_session() as session, session.begin():
        message = MessageModel(
            user_id=user_id,
            title=title,
            content=f"{title} content",
            message_type=message_type,
            is_read=is_read,
        )
        session.add(message)
        await session.flush()
        return message.id


async def _create_messages_via_service(user_id: int, title: str, message_type: str, dedupe_key: str) -> int:
    async with async_db_session() as session, session.begin():
        return await MessageService.create_messages(
            session,
            [user_id],
            title=title,
            content=f"{title} content",
            message_type=message_type,
            dedupe_key=dedupe_key,
        )


async def _seed_workflow_run(orchestration_name: str) -> int:
    async with async_db_session() as session, session.begin():
        run = OrchestrationRunModel(orchestration_id=1, orchestration_name=orchestration_name, status="running")
        session.add(run)
        await session.flush()
        return run.id


def test_message_list_unread_and_mark_read(test_client: TestClient) -> None:
    headers, user_id = _login(test_client)
    other_headers, other_id = _login(test_client, "admin", "admin123")
    portal = test_client.portal
    assert portal is not None
    tag = f"msg-test-{uuid4().hex[:8]}"

    before = _unread(test_client, headers)
    first_id = portal.call(_seed_message, user_id, f"{tag}-first", tag)
    second_id = portal.call(_seed_message, user_id, f"{tag}-second", tag)
    other_id_msg = portal.call(_seed_message, other_id, f"{tag}-other", tag)
    assert _unread(test_client, headers) == before + 2

    other_after_seed = _unread(test_client, other_headers)
    resp = test_client.get(
        "/system/message/list",
        params={"page_no": 1, "page_size": 100, "message_type": tag},
        headers=headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["total"] == 2
    assert {item["title"] for item in data["items"]} == {f"{tag}-first", f"{tag}-second"}
    assert all(item["is_read"] is False for item in data["items"])
    assert other_id_msg not in {item["id"] for item in data["items"]}

    read_one = test_client.post("/system/message/read", json={"message_ids": [first_id]}, headers=headers)
    assert read_one.json()["data"]["unread"] == before + 1
    # 重复标记幂等
    again = test_client.post("/system/message/read", json={"message_ids": [first_id]}, headers=headers)
    assert again.json()["data"]["unread"] == before + 1
    # 不能标记别人的消息
    foreign = test_client.post("/system/message/read", json={"message_ids": [other_id_msg]}, headers=headers)
    assert foreign.json()["data"]["unread"] == before + 1
    assert _unread(test_client, other_headers) == other_after_seed
    # 未读过滤只剩第二条
    unread_only = test_client.get(
        "/system/message/list",
        params={"page_no": 1, "page_size": 100, "message_type": tag, "is_read": False},
        headers=headers,
    )
    assert [item["id"] for item in unread_only.json()["data"]["items"]] == [second_id]
    read_only = test_client.get(
        "/system/message/list",
        params={"page_no": 1, "page_size": 100, "message_type": tag, "is_read": True},
        headers=headers,
    )
    assert [item["id"] for item in read_only.json()["data"]["items"]] == [first_id]

    # 缺省标记全部未读，且只影响当前用户
    cleared = test_client.post("/system/message/read", json={}, headers=headers)
    assert cleared.json()["data"]["unread"] == 0
    assert _unread(test_client, other_headers) == other_after_seed


def test_message_endpoints_require_login(test_client: TestClient) -> None:
    assert test_client.get("/system/message/list").status_code == 401
    assert test_client.get("/system/message/unread-count").status_code == 401
    assert test_client.post("/system/message/read", json={}).status_code == 401


def test_create_messages_dedupe(test_client: TestClient) -> None:
    headers, user_id = _login(test_client)
    portal = test_client.portal
    assert portal is not None
    tag = f"msg-dedupe-{uuid4().hex[:8]}"
    before = _unread(test_client, headers)

    first = portal.call(_create_messages_via_service, user_id, f"{tag}-title", tag, f"dedupe-{tag}")
    second = portal.call(_create_messages_via_service, user_id, f"{tag}-title", tag, f"dedupe-{tag}")

    assert first == 1
    assert second == 0
    assert _unread(test_client, headers) == before + 1


def test_workflow_notifications_write_messages(test_client: TestClient) -> None:
    _, admin_id = _login(test_client, "admin", "admin123")
    headers = dict(_login(test_client, "admin", "admin123")[0])
    portal = test_client.portal
    assert portal is not None

    from app.modules.task.orchestration.dbos_workflows import (
        _create_workflow_approval_messages,
        _create_workflow_result_message,
    )

    workflow_id = f"wf-{uuid4().hex[:12]}"
    tag = f"workflow-msg-{uuid4().hex[:8]}"
    run_id = portal.call(_seed_workflow_run, tag)
    before = _unread(test_client, headers)

    created = portal.call(
        _create_workflow_approval_messages,
        workflow_id,
        run_id,
        "approve-node",
        "审批节点",
        "请审批该流程",
        admin_id,
    )
    assert created >= 1
    again = portal.call(
        _create_workflow_approval_messages,
        workflow_id,
        run_id,
        "approve-node",
        "审批节点",
        "请审批该流程",
        admin_id,
    )
    assert again == 0
    assert _unread(test_client, headers) == before + 1

    pending = test_client.get(
        "/system/message/list",
        params={"page_no": 1, "page_size": 100, "message_type": "workflow_approval"},
        headers=headers,
    ).json()["data"]["items"]
    assert any(item["title"] == "待审批：审批节点" and item["biz_id"] == f"{workflow_id}:approve-node" for item in pending)

    result = portal.call(
        _create_workflow_result_message,
        workflow_id,
        run_id,
        admin_id,
        "failed",
        "人工审批被拒绝",
    )
    assert result == 1
    assert portal.call(
        _create_workflow_result_message,
        workflow_id,
        run_id,
        admin_id,
        "failed",
        "人工审批被拒绝",
    ) == 0
    failed = test_client.get(
        "/system/message/list",
        params={"page_no": 1, "page_size": 100, "message_type": "workflow_result"},
        headers=headers,
    ).json()["data"]["items"]
    assert any("人工审批被拒绝" in (item["content"] or "") for item in failed)
