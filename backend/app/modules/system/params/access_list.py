"""访问控制名单领域模型。

黑白名单是安全策略，不是普通文本配置。使用结构化条目统一存储：
value/type/remark/enabled。数据库 sys_param 为唯一事实源，Redis 只做缓存。
"""

from __future__ import annotations

import json
from ipaddress import ip_address, ip_network
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

AccessValueType = Literal["ip", "cidr"]

ACCESS_LIST_KEYS = frozenset({"ip_white_list", "ip_black_list"})


class AccessListEntry(BaseModel):
    """单条 IP/CIDR 访问控制记录。"""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    value: str = Field(..., min_length=1, max_length=64, description="IP 或 CIDR")
    type: AccessValueType = Field(default="ip", description="ip / cidr")
    remark: str = Field(default="", max_length=200, description="备注（谁、用途）")
    enabled: bool = Field(default=True, description="是否启用")

    @field_validator("value")
    @classmethod
    def validate_value(cls, value: str) -> str:
        value = value.strip()
        if not value or " " in value or "/" in value and value.count("/") != 1:
            raise ValueError("IP/CIDR 格式不正确")
        return value

    @model_validator(mode="after")
    def validate_network(self) -> "AccessListEntry":
        try:
            if self.type == "cidr":
                ip_network(self.value, strict=True)
            else:
                ip_address(self.value)
        except ValueError as exc:
            raise ValueError(f"{self.type.upper()} 格式不正确: {self.value}") from exc
        return self


class AccessList(BaseModel):
    """访问控制名单载荷；按数组存储，顺序即展示顺序。"""

    model_config = ConfigDict(extra="forbid")

    entries: list[AccessListEntry] = Field(default_factory=list)


def parse_access_list(raw: str | None) -> list[AccessListEntry]:
    """解析并校验名单 JSON；非法配置直接报错，不做宽松降级。"""
    if raw is None or not raw.strip():
        return []
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError("访问控制名单必须是合法 JSON 数组") from exc
    if not isinstance(payload, list):
        raise ValueError("访问控制名单必须是 JSON 数组")
    return [AccessListEntry.model_validate(item) for item in payload]


def dump_access_list(entries: list[AccessListEntry]) -> str:
    """序列化为统一 JSON；禁止 None/非规范字段。"""
    return json.dumps(
        [entry.model_dump(mode="json") for entry in entries],
        ensure_ascii=False,
        separators=(",", ":"),
    )


def match_ip(client_ip: str | None, entries: list[AccessListEntry]) -> bool:
    """按启用条目匹配 IP；精确 IP 或 CIDR，不做字符串前缀匹配。"""
    if not client_ip:
        return False
    try:
        address = ip_address(client_ip)
    except ValueError:
        return False
    for entry in entries:
        if not entry.enabled:
            continue
        try:
            if entry.type == "ip":
                if address == ip_address(entry.value):
                    return True
            elif address in ip_network(entry.value, strict=True):
                return True
        except ValueError:
            continue
    return False
