"""出站 HTTP 地址校验（SSRF 防护）单元测试。"""

from __future__ import annotations

import pytest

from app.config.setting import settings
from app.utils import ssrf_guard


@pytest.mark.parametrize(
    "address",
    [
        "127.0.0.1",
        "10.0.0.1",
        "169.254.169.254",
        "0.0.0.0",
        "100.64.0.1",
        "224.0.0.1",
        "::1",
        "fc00::1",
        "fe80::1",
        "::ffff:127.0.0.1",
    ],
)
def test_validate_outbound_url_blocks_non_public_address(
    monkeypatch: pytest.MonkeyPatch, address: str
) -> None:
    monkeypatch.setattr(ssrf_guard, "_resolve_host", lambda host, port: [address])
    with pytest.raises(ValueError, match="不允许访问"):
        ssrf_guard.validate_outbound_url("https://example.com/v1")


def test_validate_outbound_url_rejects_mixed_resolution(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        ssrf_guard,
        "_resolve_host",
        lambda host, port: ["93.184.216.34", "10.0.0.1"],
    )
    with pytest.raises(ValueError, match="不允许访问"):
        ssrf_guard.validate_outbound_url("https://example.com/v1")


def test_validate_outbound_url_allows_public_address(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssrf_guard, "_resolve_host", lambda host, port: ["93.184.216.34"])
    url = " https://example.com/v1 "
    assert ssrf_guard.validate_outbound_url(url) == "https://example.com/v1"


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com/v1",
        "file:///etc/passwd",
        "http://",
        "http:///v1",
        "javascript:alert(1)",
    ],
)
def test_validate_outbound_url_rejects_invalid_url(url: str) -> None:
    with pytest.raises(ValueError):
        ssrf_guard.validate_outbound_url(url)


def test_validate_outbound_url_rejects_dns_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    import socket

    def _fail(host: str, port: int, *args, **kwargs):
        raise OSError("dns unavailable")

    monkeypatch.setattr(socket, "getaddrinfo", _fail)
    with pytest.raises(ValueError, match="无法解析"):
        ssrf_guard.validate_outbound_url("https://example.com/v1")


def test_validate_outbound_url_allows_configured_private_host(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", ["localhost"])
    monkeypatch.setattr(ssrf_guard, "_resolve_host", lambda host, port: ["127.0.0.1"])
    url = "http://localhost:11434/v1"
    assert ssrf_guard.validate_outbound_url(url) == url


def test_validate_outbound_url_allows_configured_private_cidr(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", ["10.0.0.0/8"])
    monkeypatch.setattr(ssrf_guard, "_resolve_host", lambda host, port: ["10.1.2.3"])
    url = "http://10.1.2.3:8080/v1"
    assert ssrf_guard.validate_outbound_url(url) == url


def test_validate_outbound_url_allowlist_does_not_match_suffix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", ["localhost"])
    monkeypatch.setattr(ssrf_guard, "_resolve_host", lambda host, port: ["127.0.0.1"])
    with pytest.raises(ValueError, match="不允许访问"):
        ssrf_guard.validate_outbound_url("http://localhost.evil.example/v1")


async def test_validate_outbound_url_async(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ssrf_guard, "_resolve_host", lambda host, port: ["127.0.0.1"])
    with pytest.raises(ValueError, match="不允许访问"):
        await ssrf_guard.validate_outbound_url_async("http://example.com/v1")
