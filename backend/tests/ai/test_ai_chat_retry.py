"""普通聊天走实际 Agno + OpenAI SDK，仅在 HTTP 传输边界模拟模型。"""

import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from starlette.websockets import WebSocketDisconnect

from app.modules.ai.chat import chat_router, service
from app.utils.ai_factory import settings

MODEL = {"model_id": "local", "api_key": "fake", "base_url": "http://127.0.0.1:1/v1"}
AUTH = SimpleNamespace(user=SimpleNamespace(id=1, username="tester", is_superuser=True), permissions=["*:*:*"])


def _frame(content):
    data = {"id": "e2e", "created": 1, "model": "local", "object": "chat.completion.chunk", "choices": [{"index": 0, "delta": {"role": "assistant", "content": content}, "finish_reason": None}]}
    return f"data: {json.dumps(data)}\n\n".encode()


def _success(stream):
    if stream:
        return httpx.Response(200, content=_frame("answer") + b"data: [DONE]\n\n", headers={"content-type": "text/event-stream"})
    return _completion({"role": "assistant", "content": "answer"}, "stop")


def _completion(message, reason):
    return httpx.Response(200, json={"id": "e2e", "created": 1, "model": "local", "object": "chat.completion", "choices": [{"index": 0, "message": message, "finish_reason": reason}]})


@pytest.fixture
def model(monkeypatch):
    for key in ("AI_ENABLE_REASONING", "AI_ENABLE_USER_MEMORY", "AI_ENABLE_SESSION_SUMMARY", "AI_ENABLE_TOOL_COMPRESSION"):
        monkeypatch.setattr(settings, key, False)
    # 传输层被 mock 到 127.0.0.1；SSRF 校验要求本机地址显式加入允许列表
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", ["127.0.0.1"])
    session = SimpleNamespace(session_data={"mode": "project", "skill_codes": [], "mcp_server_codes": []})
    crud = SimpleNamespace(db=None, get_by_id=AsyncMock(return_value=session))
    monkeypatch.setattr(service, "ChatSessionCRUD", lambda auth: crud)
    monkeypatch.setattr(service.ChatService, "get_session", AsyncMock(return_value=SimpleNamespace(messages=[])))
    monkeypatch.setattr(chat_router, "websocket_authenticate", AsyncMock(return_value=(AUTH, None)))
    monkeypatch.setattr(chat_router, "get_user_model_config", AsyncMock(return_value=MODEL))
    calls = []

    def install(handler):
        async def respond(self, request):
            calls.append((str(request.url), json.loads(request.content)))
            return handler(len(calls))

        monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", respond)
        return calls

    return install


async def _ask(stream, tools=False):
    chat = service.ChatService(AUTH)
    if stream:
        query = service.ChatQuerySchema(message="hello", session_id="s", use_tools=tools)
        return "".join([text async for text in chat.chat_query(query, model_config=MODEL) if text])
    result = await chat.chat_non_stream("hello", "s", model_config=MODEL, use_tools=tools)
    return result["response"]


@pytest.mark.parametrize(("options", "expected"), [({"chat_retry": False}, 1), ({}, 3)])
async def test_approval_disables_sdk_retries_but_other_consumers_keep_default(model, options, expected):
    calls = model(lambda n: httpx.Response(503, json={"error": {"message": "failed"}}, headers={"retry-after-ms": "1"}))
    team = service.AgnoFactory().create_agent("tester", "team", "s", model_config=MODEL, **options)
    await team.arun(input="hello")
    assert len(calls) == expected
    assert team.model.get_async_client().max_retries == expected - 1
    await team.model.get_async_client().close()


@pytest.mark.parametrize("stream", [True, False])
@pytest.mark.parametrize(("failure", "expected"), [(429, 2), (503, 2), (httpx.ConnectTimeout, 2), (httpx.ReadTimeout, 1), (401, 1)])
async def test_retry_only_safe_initial_failure(model, stream, failure, expected):
    def handler(n):
        if n > 1:
            return _success(stream)
        if isinstance(failure, int):
            return httpx.Response(failure, json={"error": {"message": "failed"}}, headers={"retry-after-ms": "1"})
        raise failure("timeout")

    calls = model(handler)
    answer = await _ask(stream)
    assert len(calls) == expected
    assert calls[0][0] == "http://127.0.0.1:1/v1/chat/completions" and calls[0][1]["model"] == "local"
    assert calls == [calls[0]] * expected
    if expected == 2:
        assert answer == "answer"
    else:
        assert answer and "answer" not in answer


@pytest.mark.parametrize("stream", [True, False])
async def test_retry_budget_exhausted(model, stream):
    calls = model(lambda n: httpx.Response(429, json={"error": {"message": "busy"}}, headers={"retry-after-ms": "1"}))
    answer = await _ask(stream)
    assert len(calls) == 2
    assert answer and "answer" not in answer and "busy" not in answer


async def test_tool_then_failure_never_retried(model, monkeypatch):
    effects = []

    def write_once() -> str:
        effects.append("written")
        return "done"

    monkeypatch.setattr(service.ChatService, "_chat_tools", lambda *args, **kwargs: [write_once])
    call = {"id": "e2e", "type": "function", "function": {"name": "write_once", "arguments": "{}"}}
    calls = model(
        lambda n: _completion({"role": "assistant", "tool_calls": [call]}, "tool_calls") if n == 1 else httpx.Response(503, json={"error": {"message": "failed"}}, headers={"retry-after-ms": "1"})
    )
    await _ask(False, tools=True)
    assert effects == ["written"]
    assert len(calls[1:]) == 1
    assert calls[1][1]["messages"][-1]["role"] == "tool"


async def test_failure_after_content_does_not_replay(model):
    class Broken(httpx.AsyncByteStream):
        async def __aiter__(self):
            yield _frame("partial")
            raise httpx.ReadError("dropped")

    calls = model(lambda n: httpx.Response(200, stream=Broken(), headers={"content-type": "text/event-stream"}))
    answer = await _ask(True)
    assert len(calls) == 1
    assert answer.startswith("partial") and answer.count("partial") == 1


@pytest.mark.parametrize("disconnect", [False, True])
async def test_cancel_blocked_stream_and_reuse_connection(model, disconnect):
    waiting, closed, resumed = asyncio.Event(), asyncio.Event(), asyncio.Event()
    incoming, outgoing = asyncio.Queue(), asyncio.Queue()

    class Blocked(httpx.AsyncByteStream):
        async def __aiter__(self):
            if not disconnect:
                yield _frame("partial")
            waiting.set()
            if not disconnect:
                await resumed.wait()
                yield _frame("continued")
            await asyncio.Event().wait()

        async def aclose(self):
            closed.set()

    async def receive():
        item = await incoming.get()
        if item is None:
            raise WebSocketDisconnect()
        if item.get("session_id") == "other":
            resumed.set()
        return json.dumps(item)

    calls = model(lambda n: httpx.Response(200, stream=Blocked(), headers={"content-type": "text/event-stream"}) if n == 1 else _success(True))
    ws = SimpleNamespace(client="local", app=SimpleNamespace(state=SimpleNamespace(redis=None)), accept=AsyncMock(), close=AsyncMock(), receive_text=receive, send_text=outgoing.put)
    task = asyncio.create_task(chat_router.websocket_chat_controller(ws))
    try:
        async with asyncio.timeout(3):
            await incoming.put({"message": "hello", "session_id": "s"})
            await waiting.wait()
            if disconnect:
                await incoming.put(None)
            else:
                assert await outgoing.get() == "partial"
                await incoming.put({"action": "stop", "session_id": "other"})
                assert await outgoing.get() == "continued"
                await incoming.put({"action": "stop", "session_id": "s"})
                assert await outgoing.get() == "[STOPPED]"
            await closed.wait()
            assert len(calls) == 1
            if not disconnect:
                await incoming.put({"message": "next", "session_id": "s"})
                assert await outgoing.get() == "answer"
                assert await outgoing.get() == "[DONE]"
                assert len(calls) == 2
                await incoming.put(None)
            await task
            assert outgoing.empty()
    finally:
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
