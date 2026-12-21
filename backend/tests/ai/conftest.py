"""AI 测试的公共 fixture。"""

from __future__ import annotations

import pytest

from app.config.setting import settings


@pytest.fixture(autouse=True)
def _allow_offline_probe_test_hosts(monkeypatch: pytest.MonkeyPatch) -> None:
    """这些离线单测会 mock httpx；给假域名显式放行，避免真实 DNS 解析。"""
    monkeypatch.setattr(
        settings,
        "OUTBOUND_HTTP_ALLOWED_HOSTS",
        [*settings.OUTBOUND_HTTP_ALLOWED_HOSTS, "api.example.com", "example.invalid", "x"],
    )
