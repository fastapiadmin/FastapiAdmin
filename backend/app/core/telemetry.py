"""FastAPI 原生 OpenTelemetry 配置。"""

from __future__ import annotations

import os
from typing import Any

from app.config.setting import settings


def _excluded(scope: dict[str, Any]) -> bool:
    """健康检查、文档等非业务请求不进入追踪。"""
    path = str(scope.get("path") or "")
    paths = [item.strip() for item in settings.FASTAPI_OTEL_EXCLUDE_PATHS.split(",") if item.strip()]
    return any(path == item or path.endswith(item) for item in paths)


def build_fastapi_telemetry() -> dict[str, Any]:
    """按配置生成 FastAPI telemetry 字典。

    默认关闭；开启后按官方字段选择 traces/metrics/logs/operation spans，
    支持控制台 exporter 与 OTLP auto_configure。
    """
    if not settings.FASTAPI_OTEL_ENABLED:
        return {"tracing": False, "metrics": False, "logs": False}

    os.environ.setdefault("OTEL_SERVICE_NAME", settings.FASTAPI_OTEL_SERVICE_NAME)
    telemetry: dict[str, Any] = {
        "tracing": True,
        "metrics": settings.FASTAPI_OTEL_METRICS,
        "logs": settings.FASTAPI_OTEL_LOGS,
        "operation_spans": settings.FASTAPI_OTEL_OPERATION_SPANS,
        "exclude": _excluded,
        "auto_configure": settings.FASTAPI_OTEL_AUTO_CONFIGURE,
    }

    if settings.FASTAPI_OTEL_CONSOLE_EXPORTER:
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

        provider = TracerProvider()
        provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))
        telemetry["tracer_provider"] = provider
        telemetry["auto_configure"] = False

    return telemetry
