"""任务编排内置动作。

这些函数注册在 cronjob 的 handlers 包内，因此既能在定时任务节点里使用，
也能被任务编排画布直接拖拽执行。全部为同步函数，编排引擎会放到线程池执行。
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime
from typing import Any

from app.core.logger import logger
from app.utils.ssrf_guard import validate_outbound_url

from .base import HandlerParam, HandlerSpec

_ALLOWED_METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
_MAX_BODY = 64 * 1024


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    """重定向到内网/保留地址时立即拒绝，不跟随跳转。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_outbound_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _parse_json_mapping(value: Any) -> dict[str, str]:
    if value is None or value == "":
        return {}
    if isinstance(value, dict):
        return {str(key): str(item) for key, item in value.items()}
    if isinstance(value, str):
        parsed = json.loads(value)
        if not isinstance(parsed, dict):
            raise ValueError("headers 必须是 JSON 对象")
        return {str(key): str(item) for key, item in parsed.items()}
    raise ValueError("headers 必须是 JSON 对象")


def http_request(
    url: str,
    method: str = "GET",
    headers: Any = None,
    body: str | None = None,
    timeout: int = 10,
) -> dict[str, Any]:
    """发起一次 HTTP 请求，返回状态码与响应体。

    参数:
    - url (str): http/https 地址。
    - method (str): GET/POST/PUT/PATCH/DELETE。
    - headers (Any): JSON 对象或 JSON 字符串。
    - body (str | None): 请求体文本。
    - timeout (int): 超时秒数，1–60。

    返回:
    - dict: status/ok/body/elapsed_ms。
    """
    url = (url or "").strip()
    if not url.startswith(("http://", "https://")):
        raise ValueError("url 必须是 http:// 或 https:// 地址")
    validate_outbound_url(url)
    verb = (method or "GET").strip().upper()
    if verb not in _ALLOWED_METHODS:
        raise ValueError(f"不支持的 method: {verb}")
    timeout = max(1, min(int(timeout or 10), 60))
    request_headers = _parse_json_mapping(headers)
    data = (body or "").encode("utf-8") if body else None
    if data and "Content-Type" not in request_headers:
        request_headers["Content-Type"] = "application/json"

    request = urllib.request.Request(url, data=data, headers=request_headers, method=verb)
    started = time.perf_counter()
    try:
        opener = urllib.request.build_opener(_SafeRedirectHandler())
        with opener.open(request, timeout=timeout) as response:
            status = int(response.status)
            raw = response.read(_MAX_BODY)
            response_headers = dict(response.headers.items())
    except urllib.error.HTTPError as exc:
        status = int(exc.code)
        raw = exc.read(_MAX_BODY)
        response_headers = dict(exc.headers.items()) if exc.headers else {}
    except urllib.error.URLError as exc:
        raise RuntimeError(f"请求失败: {exc.reason}") from exc

    text = raw.decode("utf-8", errors="replace")
    parsed: Any = None
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = None
    return {
        "status": status,
        "ok": 200 <= status < 300,
        "body": parsed if parsed is not None else text[:4000],
        "headers": response_headers,
        "elapsed_ms": round((time.perf_counter() - started) * 1000),
    }


def delay(seconds: int = 1) -> dict[str, int]:
    """暂停指定秒数，用于编排里的等待/错峰。"""
    seconds = int(seconds)
    if seconds < 0 or seconds > 30:
        raise ValueError("seconds 必须在 0–30 之间")
    time.sleep(seconds)
    return {"seconds": seconds}


def log(message: str, level: str = "info") -> dict[str, str]:
    """写一条运行日志，用于编排占位、审计或调试。"""
    text = str(message or "").strip()
    if not text:
        raise ValueError("message 不能为空")
    level = (level or "info").lower()
    if level not in {"debug", "info", "warning", "error"}:
        level = "info"
    getattr(logger, level)(f"[orchestration] {text}")
    return {"message": text, "level": level, "time": datetime.now(UTC).isoformat()}


HANDLER_SPECS = (
    HandlerSpec(
        key="orchestration.http_request",
        label="HTTP 请求",
        description="调用一个 HTTP 接口，返回状态码和 JSON/文本响应。",
        params=(
            HandlerParam("url", "请求地址", "string", True, description="http:// 或 https:// 地址"),
            HandlerParam("method", "请求方法", "string", True, "GET", "GET/POST/PUT/PATCH/DELETE"),
            HandlerParam("headers", "请求头", "json", False, description="JSON 对象，如 {\"Authorization\":\"Bearer ...\"}"),
            HandlerParam("body", "请求体", "string", False, description="字符串；JSON 请求可直接填 JSON 文本"),
            HandlerParam("timeout", "超时（秒）", "int", False, 10, "1–60 秒", 1, 60),
        ),
    ),
    HandlerSpec(
        key="orchestration.delay",
        label="延时等待",
        description="在节点之间等待一段时间，常用于错峰或等待外部任务完成。",
        params=(
            HandlerParam("seconds", "等待秒数", "int", True, 1, "0–30 秒", 0, 30),
        ),
    ),
    HandlerSpec(
        key="orchestration.log",
        label="写运行日志",
        description="向服务端日志写一条编排记录，适合做占位、审计或调试。",
        params=(
            HandlerParam("message", "日志内容", "string", True, description="支持引用节点的文字说明"),
            HandlerParam("level", "日志级别", "string", False, "info", "debug/info/warning/error"),
        ),
    ),
)
