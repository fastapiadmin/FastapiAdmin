"""AI 回答反馈：收集、列表与 Agno Eval Suite 回流测试。"""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.modules.task.ai.chat.crud import ChatSessionCRUD
from app.modules.task.ai.chat.feedback_service import feedback_to_case

CHAT_PREFIX = "/task/ai/chat"


def _feedback_payload(**overrides) -> dict:
    payload = {
        "session_id": f"it-feedback-{uuid.uuid4().hex[:8]}",
        "message_id": f"msg-{uuid.uuid4().hex[:8]}",
        "question": "如何配置 AI 模型？",
        "answer": "在 AI 工作台的模型配置里填写。",
        "rating": "down",
        "comment": "没有给出具体步骤",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def fake_session(monkeypatch: pytest.MonkeyPatch):
    async def fake_get_by_id(self, session_id):
        return SimpleNamespace(session_id=session_id)

    monkeypatch.setattr(ChatSessionCRUD, "get_by_id", fake_get_by_id)


def test_feedback_to_case_input_and_default_criteria() -> None:
    case = feedback_to_case("如何配置 AI 模型？")
    assert case["input"] == "如何配置 AI 模型？"
    assert "准确回应" in case["criteria"]
    assert "没有给出" not in case["criteria"]


def test_feedback_to_case_embeds_user_comment() -> None:
    case = feedback_to_case("如何配置 AI 模型？", "没有给出具体步骤")
    assert case["input"] == "如何配置 AI 模型？"
    assert "没有给出具体步骤" in case["criteria"]


def test_feedback_submit_upsert_and_list(test_client, auth_headers, fake_session) -> None:
    payload = _feedback_payload()
    created = test_client.post(f"{CHAT_PREFIX}/feedback", json=payload, headers=auth_headers)
    assert created.status_code == 200, created.text
    data = created.json()["data"]
    assert data["rating"] == "down"
    assert data["comment"] == "没有给出具体步骤"
    feedback_id = data["id"]

    # 同一会话同一消息再次评价：覆盖旧值而不是新增一行
    again = test_client.post(
        f"{CHAT_PREFIX}/feedback",
        json={**payload, "rating": "up", "comment": ""},
        headers=auth_headers,
    )
    assert again.status_code == 200, again.text
    assert again.json()["data"]["id"] == feedback_id
    assert again.json()["data"]["rating"] == "up"

    listing = test_client.get(
        f"{CHAT_PREFIX}/feedback/list",
        params={"session_id": payload["session_id"]},
        headers=auth_headers,
    )
    assert listing.status_code == 200, listing.text
    items = listing.json()["data"]
    assert [item["id"] for item in items] == [feedback_id]
    assert items[0]["rating"] == "up"


def test_feedback_rejects_missing_or_foreign_session(test_client, auth_headers, monkeypatch) -> None:
    async def missing(self, session_id):
        return None

    monkeypatch.setattr(ChatSessionCRUD, "get_by_id", missing)
    resp = test_client.post(f"{CHAT_PREFIX}/feedback", json=_feedback_payload(), headers=auth_headers)
    assert resp.status_code == 400, resp.text
    assert resp.json()["success"] is False
    assert "会话不存在" in resp.json()["msg"]


def test_feedback_eval_reuses_native_suite(test_client, auth_headers, fake_session, monkeypatch) -> None:
    import app.modules.task.ai.chat.evaluation as evaluation

    payload = _feedback_payload()
    created = test_client.post(f"{CHAT_PREFIX}/feedback", json=payload, headers=auth_headers)
    assert created.status_code == 200, created.text
    feedback_id = created.json()["data"]["id"]

    captured: dict = {}

    async def fake_run_native_suite(auth, redis, name, cases, team_code="", min_pass_rate=0.8):
        captured.update(name=name, cases=cases, team_code=team_code, min_pass_rate=min_pass_rate)
        return {
            "eval_id": 999,
            "total": len(cases),
            "passed": 1,
            "pass_rate": 1.0,
            "gate_passed": True,
            "min_pass_rate": min_pass_rate,
        }

    monkeypatch.setattr(evaluation, "run_native_suite", fake_run_native_suite)
    resp = test_client.post(
        f"{CHAT_PREFIX}/feedback/eval",
        json={"feedback_ids": [feedback_id]},
        headers=auth_headers,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["eval_id"] == 999
    assert data["total"] == 1
    assert data["feedback_ids"] == [feedback_id]

    assert captured["name"] == "用户反馈评测"
    assert captured["team_code"] == ""
    assert captured["min_pass_rate"] == 0.8
    assert captured["cases"] == [
        feedback_to_case(payload["question"], payload["comment"]),
    ]

    listed = test_client.get(
        f"{CHAT_PREFIX}/feedback/list",
        params={"session_id": payload["session_id"]},
        headers=auth_headers,
    )
    assert listed.status_code == 200, listed.text
    assert listed.json()["data"][0]["eval_record_id"] == 999


def test_feedback_eval_rejects_unknown_ids(test_client, auth_headers, monkeypatch) -> None:
    async def fake_run_native_suite(*args, **kwargs):
        raise AssertionError("不应调用评测")

    import app.modules.task.ai.chat.evaluation as evaluation

    monkeypatch.setattr(evaluation, "run_native_suite", fake_run_native_suite)
    resp = test_client.post(
        f"{CHAT_PREFIX}/feedback/eval",
        json={"feedback_ids": [987654321]},
        headers=auth_headers,
    )
    assert resp.status_code == 400, resp.text
    assert resp.json()["success"] is False
