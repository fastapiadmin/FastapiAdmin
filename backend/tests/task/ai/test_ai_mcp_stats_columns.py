"""MCP 调用统计只查询聚合所需列，不读取操作日志大字段。"""

from datetime import UTC, datetime
from types import SimpleNamespace

from app.modules.task.ai.management.service import AiMcpService


class _Result:
    def __init__(self, rows) -> None:
        self._rows = rows

    def all(self):
        return self._rows


class _DB:
    def __init__(self) -> None:
        self.statements = []
        self._call = 0

    async def execute(self, statement):
        self.statements.append(statement)
        if self._call == 0:
            self._call = 1
            return _Result(
                [
                    ("/ai/tool/mcp_demo_search", 200, "0.01s", datetime.now(UTC)),
                    ("/ai/tool/mcp_demo_search", 500, "bad", None),
                ]
            )
        return _Result([("demo", "Demo")])


async def test_mcp_stats_selects_only_needed_log_columns() -> None:
    db = _DB()
    result = await AiMcpService(SimpleNamespace(), db).stats(7)

    selected = set(db.statements[0].selected_columns.keys())
    assert selected == {"request_path", "response_code", "process_time", "created_time"}
    assert result["total"] == 2
    assert result["items"][0]["success"] == 1
    assert result["items"][0]["errors"] == 1
    assert result["items"][0]["server_code"] == "demo"
