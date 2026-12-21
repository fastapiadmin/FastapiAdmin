"""任务编排 HTTP 请求的 SSRF 防护回归测试。"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.config.setting import settings
from app.modules.task.cronjob.node.handlers import orchestration


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # noqa: ANN002
        pass

    def do_GET(self) -> None:
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "http://169.254.169.254/latest/meta-data/")
            self.end_headers()
            return
        body = json.dumps({"ok": True}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


@pytest.fixture()
def local_http_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_http_request_blocks_loopback_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", [])
    with pytest.raises(ValueError, match="不允许访问"):
        orchestration.http_request("http://127.0.0.1:8001/health")


def test_http_request_allows_explicit_host_but_blocks_redirect_to_metadata(
    monkeypatch: pytest.MonkeyPatch, local_http_server: str
) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", ["127.0.0.1"])

    result = orchestration.http_request(f"{local_http_server}/ok")
    assert result["status"] == 200
    assert result["ok"] is True
    assert result["body"] == {"ok": True}

    with pytest.raises(ValueError, match="不允许访问"):
        orchestration.http_request(f"{local_http_server}/redirect")
