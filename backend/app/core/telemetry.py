"""FastAPI 原生 OpenTelemetry 配置。"""

from __future__ import annotations

import os
from typing import Any

from app.config.setting import settings


def build_fastapi_telemetry() -> dict[str, Any]:
    """按环境变量生成 FastAPI telemetry 配置。

    - 默认关闭，避免没有 collector 时产生无效上报
    - 开启控制台 exporter 时直接输出 Span，适合本地体验
    - 配置 OTEL_EXPORTER_OTLP_ENDPOINT 时使用 FastAPI 原生 OTLP 自动配置
    """
    if not settings.FASTAPI_OTEL_ENABLED:
        return {"tracing": False, "metrics": False, "logs": False}

    os.environ.setdefault("OTEL_SERVICE_NAME", settings.FASTAPI_OTEL_SERVICE_NAME)
    telemetry: dict[str, Any] = {
        "tracing": True,
        "metrics": False,
        "logs": False,
        "auto_configure": bool(os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT")),
    }

    if settings.FASTAPI_OTEL_CONSOLE_EXPORTER:
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import ConsoleSpanExporter, SimpleSpanProcessor

        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(ConsoleSpanExporter()))
        telemetry["tracer_provider"] = provider
        telemetry["auto_configure"] = False

    return telemetry
