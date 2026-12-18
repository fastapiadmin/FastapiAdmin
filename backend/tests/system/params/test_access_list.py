"""IP/CIDR 黑白名单领域模型测试。"""

import pytest

from app.modules.system.params.access_list import (
    AccessListEntry,
    dump_access_list,
    match_ip,
    parse_access_list,
)


def test_access_list_round_trip_and_match() -> None:
    entries = parse_access_list(
        '[{"value":"10.0.0.0/8","type":"cidr","remark":"公司内网","enabled":true},'
        '{"value":"8.8.8.8","type":"ip","remark":"DNS","enabled":true},'
        '{"value":"192.168.1.1","type":"ip","remark":"停用","enabled":false}]'
    )
    assert match_ip("10.1.2.3", entries) is True
    assert match_ip("8.8.8.8", entries) is True
    assert match_ip("192.168.1.1", entries) is False
    assert match_ip("not-an-ip", entries) is False
    assert dump_access_list(entries).startswith('[{"value":"10.0.0.0/8"')


def test_access_list_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        AccessListEntry(value="10.0.0.0/33", type="cidr")
    with pytest.raises(ValueError):
        AccessListEntry(value="10.0.0.1/24", type="cidr")
    with pytest.raises(ValueError):
        parse_access_list('["8.8.8.8"]')
