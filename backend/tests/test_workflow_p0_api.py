"""P0 工作流 API 端到端：创建 → 编辑草稿 → 发布 → 发起 → 审批 → 完成。"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def test_workflow_p0_end_to_end(test_client: TestClient, auth_headers: dict[str, str]) -> None:
    me = test_client.get("/system/user/current/info", headers=auth_headers).json()["data"]
    uid = int(me["id"])

    name = f"P0 E2E {uuid.uuid4().hex[:6]}"
    created = test_client.post(
        "/task/workflow/create",
        json={"name": name, "description": "p0 e2e"},
        headers=auth_headers,
    )
    assert created.status_code in (200, 201), created.text
    data = created.json()["data"]
    workflow_id = data["id"]
    draft = data["draft_version"]
    definition = data["draft_definition"]
    assert draft and definition

    # 给默认审批节点设置审批人（admin）
    approval = next(node for node in definition["nodes"] if node["type"] == "approval")
    approval["assignee"] = {"kind": "user", "user_id": uid}
    saved = test_client.put(
        f"/task/workflow/drafts/{draft['id']}",
        json={"definition": definition, "layout": None, "rev": draft["rev"]},
        headers=auth_headers,
    )
    assert saved.status_code == 200, saved.text
    saved_data = saved.json()["data"]
    draft_rev = saved_data["rev"]

    published = test_client.post(
        f"/task/workflow/{workflow_id}/publish",
        json={"version_id": draft["id"], "change_note": "e2e 发布", "draft_rev": draft_rev},
        headers=auth_headers,
    )
    assert published.status_code == 200, published.text
    published_data = published.json()["data"]
    assert published_data["status"] == 0
    assert published_data["current_version"]["version"] == 1

    available = test_client.get("/task/workflow/available", headers=auth_headers)
    assert available.status_code == 200, available.text
    assert any(item["id"] == workflow_id for item in available.json()["data"])

    form = test_client.get(f"/task/workflow/{workflow_id}/form-schema", headers=auth_headers)
    assert form.status_code == 200, form.text
    assert form.json()["data"]["fields"] == []

    started = test_client.post(
        f"/task/workflow/{workflow_id}/instances",
        json={"data": {}},
        headers=auth_headers,
    )
    assert started.status_code == 200, started.text
    instance = started.json()["data"]
    assert instance["status"] == "running"
    assert instance["current_node_id"] == "n_a1"
    assert instance["my_pending_task_id"]

    pending = test_client.get("/task/workflow/tasks/pending", headers=auth_headers)
    assert pending.status_code == 200, pending.text
    tasks = pending.json()["data"]["items"]
    task = next(item for item in tasks if item["instance_id"] == instance["id"])

    approved = test_client.post(
        f"/task/workflow/tasks/{task['id']}/approve",
        json={"comment": "同意"},
        headers=auth_headers,
    )
    assert approved.status_code == 200, approved.text
    detail = approved.json()["data"]
    assert detail["status"] == "completed"
    assert detail["result"] == "approved"

    detail_resp = test_client.get(f"/task/workflow/instances/{instance['id']}", headers=auth_headers)
    assert detail_resp.status_code == 200
    assert detail_resp.json()["data"]["status"] == "completed"
    events = test_client.get(
        f"/task/workflow/instances/{instance['id']}/events",
        params={"page_no": 1, "page_size": 100},
        headers=auth_headers,
    )
    assert events.status_code == 200
    event_types = [item["type"] for item in events.json()["data"]["items"]]
    assert "instance_started" in event_types
    assert "task_created" in event_types
    assert "instance_completed" in event_types

    overview = test_client.get("/task/workflow/overview", headers=auth_headers)
    assert overview.status_code == 200
    assert overview.json()["data"]["workflow_total"] >= 1
