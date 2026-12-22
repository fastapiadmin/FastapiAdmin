"""操作日志列表只查列表字段，不读取请求/响应大文本。"""

from types import SimpleNamespace

import pytest

from app.core.base_schema import PageResultSchema
from app.modules.system.log import service as log_service
from app.modules.system.log.schema import OperationLogOutSchema


async def test_operation_log_page_loads_only_list_columns(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict = {}

    class FakeCRUD:
        def __init__(self, *args) -> None:
            pass

        async def page(self, **kwargs):
            captured.update(kwargs)
            return PageResultSchema(
                page_no=1,
                page_size=10,
                total=1,
                has_next=False,
                items=[
                    OperationLogOutSchema(
                        id=1,
                        username="admin",
                        request_path="/api/x",
                        request_method="GET",
                        response_code=200,
                    )
                ],
            )

    monkeypatch.setattr(log_service, "OperationLogCRUD", FakeCRUD)
    auth = SimpleNamespace(user=SimpleNamespace(is_superuser=True))
    result = await log_service.OperationLogService(auth, object()).page(1, 10)

    assert len(result.items) == 1
    columns = {column.key for column in captured["load_columns"]}
    assert "request_payload" not in columns
    assert "response_json" not in columns
    assert {
        "username",
        "description",
        "request_path",
        "request_method",
        "response_code",
        "process_time",
        "request_ip",
    } <= columns
