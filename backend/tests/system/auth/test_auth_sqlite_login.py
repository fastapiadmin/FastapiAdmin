"""SQLite 登录写锁回归：登录事务不得被独立登录日志事务卡住。"""

import time


def test_sqlite_login_is_fast(test_client) -> None:
    started = time.monotonic()
    resp = test_client.post(
        "/system/auth/login",
        data={"username": "admin", "password": "admin123"},
    )
    elapsed = time.monotonic() - started
    assert resp.status_code == 200, resp.text
    assert elapsed < 10, f"SQLite login took {elapsed:.1f}s, likely blocked by database write lock"
