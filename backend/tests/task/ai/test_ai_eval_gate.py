"""AI 评测基线门禁：用例加载、参数传递、退出码与查询接口。"""

from __future__ import annotations

import json

import pytest

from app.modules.task.ai.chat import eval_gate

CHAT_PREFIX = "/task/ai/chat"


def test_load_golden_cases() -> None:
    cases = eval_gate.load_golden_cases()
    assert len(cases) >= 20
    assert all(item["id"] and item["input"] and item["criteria"] for item in cases)
    assert len({item["id"] for item in cases}) == len(cases)
    assert {item["tag"] for item in cases} >= {"basics", "instruction", "code", "safety", "careful"}


def test_load_golden_cases_limit() -> None:
    assert len(eval_gate.load_golden_cases(3)) == 3
    assert eval_gate.load_golden_cases(0) == eval_gate.load_golden_cases()


def test_load_golden_cases_rejects_invalid(tmp_path, monkeypatch: pytest.MonkeyPatch) -> None:
    bad = tmp_path / "golden.json"
    bad.write_text(json.dumps({"cases": [{"id": "x", "input": "q"}]}), encoding="utf-8")
    monkeypatch.setattr(eval_gate, "GOLDEN_FILE", bad)
    with pytest.raises(ValueError, match="缺少 input 或 criteria"):
        eval_gate.load_golden_cases()

    bad.write_text(
        json.dumps(
            {
                "cases": [
                    {"id": "x", "input": "q", "criteria": "c"},
                    {"id": "x", "input": "q2", "criteria": "c2"},
                ]
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="重复"):
        eval_gate.load_golden_cases()


def test_gate_exit_code() -> None:
    assert eval_gate.gate_exit_code({"gate_passed": True}) == 0
    assert eval_gate.gate_exit_code({"gate_passed": False}) == 1
    assert eval_gate.gate_exit_code({}) == 1


async def test_run_golden_gate_passes_cases_and_threshold(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    async def fake_run_native_suite(auth, redis, name, cases, team_code, min_pass_rate):
        captured.update(name=name, cases=cases, team_code=team_code, min_pass_rate=min_pass_rate)
        return {"total": len(cases), "passed": len(cases), "pass_rate": 1.0, "gate_passed": True}

    monkeypatch.setattr(
        "app.modules.task.ai.chat.evaluation.run_native_suite", fake_run_native_suite
    )
    result = await eval_gate.run_golden_gate(
        object(), object(), team_code="ops", min_pass_rate=0.9, limit=2
    )
    assert result["gate_passed"] is True
    assert captured["name"] == eval_gate.DEFAULT_GATE_NAME
    assert captured["team_code"] == "ops"
    assert captured["min_pass_rate"] == 0.9
    assert len(captured["cases"]) == 2
    assert set(captured["cases"][0]) == {"input", "criteria", "expected_tool_calls"}
    assert captured["cases"][0]["input"] == eval_gate.load_golden_cases()[0]["input"]


def test_golden_cases_endpoint(test_client, auth_headers) -> None:
    resp = test_client.get(f"{CHAT_PREFIX}/knowledge/eval/golden", headers=auth_headers)
    assert resp.status_code == 200, resp.text
    data = resp.json()["data"]
    assert data["count"] == len(data["cases"])
    assert data["count"] >= 20
    assert {"id", "tag", "input", "criteria"} <= set(data["cases"][0])
