"""AI 运维 Workflow 的结构化输出解析测试。"""

from app.modules.task.ai.ops.workflow import parse_digest_content


def test_parse_digest_json_fenced() -> None:
    result = parse_digest_content(
        '```json\n{"summary":"正常","anomalies":["无"],"actions":["保持"],"risk":"low"}\n```'
    )
    assert result == {
        "summary": "正常",
        "anomalies": ["无"],
        "actions": ["保持"],
        "risk": "low",
    }


def test_parse_digest_fallback_keeps_text() -> None:
    result = parse_digest_content("模型只返回了一段普通文本")
    assert result["summary"] == "模型只返回了一段普通文本"
    assert result["anomalies"] == []
    assert result["risk"] == "unknown"
