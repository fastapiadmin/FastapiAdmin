"""第三方日志噪音压制。"""

import logging


def test_aiosqlite_debug_is_suppressed() -> None:
    import app.core.logger  # noqa: F401

    assert logging.getLogger("aiosqlite").getEffectiveLevel() >= logging.WARNING
