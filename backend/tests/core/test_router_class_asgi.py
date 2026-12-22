"""操作日志路由的 ASGI 采集分支。"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, FastAPI, Form
from fastapi.responses import JSONResponse, Response
from fastapi.testclient import TestClient

from app.core.router_class import OperationLogRoute

background_tasks_marker: list[str] = []


def _app() -> FastAPI:
    app = FastAPI()
    r = APIRouter(route_class=OperationLogRoute)
    @r.post("/ok")
    async def ok():
        return {"a": 1}
    @r.post("/form")
    async def form(x: Annotated[str, Form()]):
        return {"x": x}
    @r.post("/big")
    async def big():
        return {"a": "x" * 5000}
    @r.post("/badjson")
    async def badjson():
        return Response("{bad", media_type="application/json")
    @r.post("/plain")
    async def plain():
        return Response("plain", media_type="text/plain")

    @r.delete("/system/log/operation/delete")
    async def delete_operation_log():
        return {"deleted": True}

    @r.post("/with-background")
    async def with_background(background_tasks: BackgroundTasks):
        async def mark():
            background_tasks_marker.append("done")

        background_tasks_marker.clear()
        background_tasks.add_task(mark)
        return JSONResponse({"ok": True})
    app.include_router(r)
    return app


def test_router_asgi_paths(monkeypatch) -> None:
    import app.core.router_class as m
    c = TestClient(_app())
    assert c.post("/ok", json={"a": 1}).status_code == 200
    assert c.post("/form", data={"x": "y"}).status_code == 200
    assert c.post("/big", json={"a": "x" * 10000}).status_code == 200
    assert c.post("/badjson").status_code == 200
    assert c.post("/plain").status_code == 200
    assert c.post("/with-background").status_code == 200
    assert background_tasks_marker == ["done"]
    monkeypatch.setattr(m, "_redact_sensitive", lambda x: (_ for _ in ()).throw(RuntimeError("x")))
    assert c.post("/ok", json={"a": 1}).status_code == 200
    assert c.post("/form", content=b"bad", headers={"content-type": "multipart/form-data; boundary=x"}).status_code in (200, 400, 422)

    called: list[dict] = []

    async def record_log(data):
        called.append(data)

    monkeypatch.setattr(m, "_write_operation_log_async", record_log)
    assert c.request("DELETE", "/system/log/operation/delete", json=[1]).status_code == 200
    assert called == []


def test_router_asgi_truncates_large_response_log(monkeypatch) -> None:
    import app.core.router_class as m

    captured: dict = {}

    async def record_log(data):
        captured.update(data)

    monkeypatch.setattr(m, "_write_operation_log_async", record_log)
    response = TestClient(_app()).post("/big", json={"a": "x" * 10000})
    assert response.status_code == 200
    assert captured["response_json"].startswith('{"a": "')
    assert "截断" in captured["response_json"]
    assert len(captured["response_json"]) < 3000
