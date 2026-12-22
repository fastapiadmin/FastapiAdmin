"""统一消息中心：站内消息 + 已发布公告/通知、未读合计与按来源已读。"""

from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.database import async_db_session
from app.modules.system.message.model import MessageModel


def _login(client: TestClient, username: str = "user", password: str = "123456") -> tuple[dict, int]:
    resp = client.post("/system/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    payload = resp.json()["data"]
    return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user_info"]["id"]


def _unread(client: TestClient, headers: dict) -> int:
    resp = client.get("/system/message/feed/unread-count", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()["data"]["unread"]


def _type_counts(client: TestClient, headers: dict) -> dict[str, dict]:
    resp = client.get("/system/message/feed/type-counts", headers=headers)
    assert resp.status_code == 200, resp.text
    return {item["message_type"]: item for item in resp.json()["data"]}


async def _seed_message(user_id: int, title: str, message_type: str) -> int:
    async with async_db_session() as session, session.begin():
        message = MessageModel(user_id=user_id, title=title, content="内容", message_type=message_type)
        session.add(message)
        await session.flush()
        return message.id


def _create_notice(client: TestClient, auth_headers: dict, title: str, notice_type: str, status: int = 1) -> int:
    resp = client.post(
        "/system/notice/create",
        json={
            "notice_title": title,
            "notice_type": notice_type,
            "notice_content": f"{title} 正文",
            "status": status,
        },
        headers=auth_headers,
    )
    assert resp.json()["success"] is True, resp.text
    return resp.json()["data"]["id"]


def test_feed_includes_message_and_published_notice(
    test_client: TestClient, auth_headers: dict
) -> None:
    headers, user_id = _login(test_client)
    portal = test_client.portal
    assert portal is not None
    tag = f"feed-{uuid4().hex[:8]}"
    before = _unread(test_client, headers)

    message_id = portal.call(_seed_message, user_id, f"{tag}-站内消息", tag)
    notice_id = _create_notice(test_client, auth_headers, f"{tag}-公告", "2")
    _create_notice(test_client, auth_headers, f"{tag}-草稿", "1", status=0)
    assert _unread(test_client, headers) == before + 2

    tag_items = [
        item
        for item in test_client.get(
            "/system/message/feed/list",
            params={"page_no": 1, "page_size": 100},
            headers=headers,
        ).json()["data"]["items"]
        if item["title"].startswith(tag)
    ]
    assert len(tag_items) == 2
    notice = next(item for item in tag_items if item["source"] == "notice")
    assert notice["id"] == notice_id
    assert notice["message_type"] == "announcement"
    assert notice["link"] is None
    assert notice["is_read"] is False
    message = next(item for item in tag_items if item["source"] == "message")
    assert message["id"] == message_id
    assert message["key"] == f"message:{message_id}"

    announcement = test_client.get(
        "/system/message/feed/list",
        params={"page_no": 1, "page_size": 100, "message_type": "announcement"},
        headers=headers,
    ).json()["data"]["items"]
    assert f"{tag}-公告" in {item["title"] for item in announcement}
    assert f"{tag}-草稿" not in {item["title"] for item in announcement}

    # 按公告来源标记已读，不影响消息；再标记消息后全部读掉的条目消失
    read_notice = test_client.post(
        "/system/message/feed/read", json={"notice_ids": [notice_id]}, headers=headers
    )
    assert read_notice.json()["data"]["unread"] == before + 1
    read_message = test_client.post(
        "/system/message/feed/read", json={"message_ids": [message_id]}, headers=headers
    )
    assert read_message.json()["data"]["unread"] == before
    unread_items = test_client.get(
        "/system/message/feed/list",
        params={"page_no": 1, "page_size": 100, "is_read": False},
        headers=headers,
    ).json()["data"]["items"]
    assert tag not in {item["title"][: len(tag)] for item in unread_items}

    # 缺省参数标记统一消息中心的全部未读
    cleared = test_client.post("/system/message/feed/read", json={}, headers=headers)
    assert cleared.json()["data"]["unread"] == 0
    assert test_client.get(
        "/system/message/feed/list", params={"page_no": 1, "page_size": 100, "is_read": False}, headers=headers
    ).json()["data"]["total"] == 0


def test_feed_requires_login(test_client: TestClient) -> None:
    assert test_client.get("/system/message/feed/list").status_code == 401
    assert test_client.get("/system/message/feed/unread-count").status_code == 401
    assert test_client.get("/system/message/feed/type-counts").status_code == 401
    assert test_client.post("/system/message/feed/read", json={}).status_code == 401


def test_feed_type_counts_cover_messages_and_published_notices(
    test_client: TestClient, auth_headers: dict
) -> None:
    headers, user_id = _login(test_client)
    portal = test_client.portal
    assert portal is not None
    tag = f"feed-count-{uuid4().hex[:8]}"
    before = _type_counts(test_client, headers)

    message_id = portal.call(_seed_message, user_id, f"{tag}-站内消息", tag)
    notice_id = _create_notice(test_client, auth_headers, f"{tag}-公告", "2")
    _create_notice(test_client, auth_headers, f"{tag}-草稿", "2", status=0)

    after = _type_counts(test_client, headers)
    assert after[tag] == {"message_type": tag, "total": 1, "unread": 1}
    before_announcement = before.get("announcement", {"total": 0, "unread": 0})
    after_announcement = after["announcement"]
    assert after_announcement["total"] == before_announcement["total"] + 1
    assert after_announcement["unread"] == before_announcement["unread"] + 1

    test_client.post(
        "/system/message/feed/read",
        json={"message_ids": [message_id], "notice_ids": [notice_id]},
        headers=headers,
    )
    read = _type_counts(test_client, headers)
    assert read[tag] == {"message_type": tag, "total": 1, "unread": 0}
    assert read["announcement"]["unread"] == before_announcement["unread"]
