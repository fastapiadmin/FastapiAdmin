"""出站 HTTP 地址校验（SSRF 防护）。

默认只允许访问解析结果为公网地址的 http/https URL。本地 Ollama 等确实需要
访问内网/回环地址的场景，应在 ``OUTBOUND_HTTP_ALLOWED_HOSTS`` 中显式配置
主机名、IP 或 CIDR 白名单。
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from urllib.parse import urlsplit

from app.config.setting import settings

_DEFAULT_PORTS = {"http": 80, "https": 443}


def _normalize_host(host: str) -> str:
    return host.strip().lower().removeprefix("[").removesuffix("]").rstrip(".")


def _host_allowed(host: str) -> bool:
    normalized = _normalize_host(host)
    try:
        host_ip = ipaddress.ip_address(normalized)
    except ValueError:
        host_ip = None
    for raw_entry in settings.OUTBOUND_HTTP_ALLOWED_HOSTS:
        entry = _normalize_host(str(raw_entry))
        if not entry:
            continue
        if normalized == entry:
            return True
        if host_ip is None:
            continue
        try:
            if host_ip in ipaddress.ip_network(entry, strict=False):
                return True
        except (TypeError, ValueError):
            continue
    return False


def _resolve_host(host: str, port: int) -> list[str]:
    """解析目标主机的全部地址；解析失败时拒绝请求。"""
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError(f"无法解析出站目标主机: {host}") from exc
    addresses = sorted({str(info[4][0]) for info in infos if info[4]})
    if not addresses:
        raise ValueError(f"无法解析出站目标主机: {host}")
    return addresses


def _is_global_address(raw_address: str) -> bool:
    try:
        address = ipaddress.ip_address(raw_address.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None:
        address = address.ipv4_mapped
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
        or getattr(address, "is_site_local", False)
        or not address.is_global
    )


def validate_outbound_url(url: str) -> str:
    """校验并返回去掉首尾空白后的出站 URL。

    校验项：仅允许 http/https、必须有主机名、解析后的每个地址都必须为公网地址
    （回环、私网、链路本地、组播、保留段以及 IPv4 映射的 IPv6 地址均拒绝）。
    """
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("出站请求地址不能为空")
    parsed = urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in _DEFAULT_PORTS:
        raise ValueError("出站请求地址必须以 http:// 或 https:// 开头")
    host = parsed.hostname
    if not host:
        raise ValueError("出站请求地址缺少主机名")
    try:
        port = parsed.port or _DEFAULT_PORTS[scheme]
    except ValueError as exc:
        raise ValueError("出站请求地址端口不合法") from exc
    if _host_allowed(host):
        return cleaned
    for address in _resolve_host(host, port):
        if not _is_global_address(address):
            raise ValueError(f"不允许访问内网、回环或保留地址: {host}")
    return cleaned


async def validate_outbound_url_async(url: str) -> str:
    """异步场景使用的校验入口（DNS 解析放到线程池，避免阻塞事件循环）。"""
    return await asyncio.to_thread(validate_outbound_url, url)
