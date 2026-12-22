"""操作日志脱敏扩展开关的回归测试。

覆盖两类容易遗漏的泄露面：
1. 非固定命名的凭据字段（连字符、大小写、*_secret / *_key 后缀）；
2. 无法解析的原始文本请求体（其中可能夹带密码/令牌）。
"""

from __future__ import annotations

from fastapi import APIRouter, FastAPI, Request
from fastapi.testclient import TestClient

from app.core.router_class import OperationLogRoute, _redact_sensitive


def test_redact_sensitive_covers_credential_key_variants_and_nesting() -> None:
    source = {
        "private_key": "pk-1",
        "access_key_secret": "ak-1",
        "secret_access_key": "ak-2",
        "Set-Cookie": "sid=1",
        "cookie": "sid=2",
        "session": "sid=3",
        "clientSecret": "cs-1",
        "nested": {
            "api-key": "ak-3",
            "items": [{"refresh_token": "rt-1"}, {"safe": "keep"}],
        },
        "max_tokens": 256,
        "total_tokens": 300,
        "session_id": "conversation-1",
    }

    result = _redact_sensitive(source)

    for key in ("private_key", "access_key_secret", "secret_access_key", "Set-Cookie", "cookie", "session", "clientSecret"):
        assert result[key] == "******", key
    assert result["nested"]["api-key"] == "******"
    assert result["nested"]["items"][0]["refresh_token"] == "******"
    assert result["nested"]["items"][1]["safe"] == "keep"
    assert result["max_tokens"] == 256
    assert result["total_tokens"] == 300
    assert result["session_id"] == "conversation-1"


def test_non_json_request_body_is_not_persisted_raw(monkeypatch) -> None:
    import app.core.router_class as router_module

    captured: dict = {}

    async def record_log(data):
        captured.update(data)

    monkeypatch.setattr(router_module, "_write_operation_log_async", record_log)

    app = FastAPI()
    router = APIRouter(route_class=OperationLogRoute)

    @router.post("/raw")
    async def raw(request: Request):
        await request.body()
        return {"ok": True}

    app.include_router(router)
    response = TestClient(app).post(
        "/raw",
        content=b"user=alice&password=raw-secret-token",
        headers={"content-type": "text/plain"},
    )

    assert response.status_code == 200
    assert "raw-secret-token" not in captured["request_payload"]
    assert "已省略" in captured["request_payload"]
