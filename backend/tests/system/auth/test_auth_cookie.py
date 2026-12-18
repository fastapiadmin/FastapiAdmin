"""refresh token HttpOnly Cookie 回归。"""

from fastapi.responses import JSONResponse

from app.config.setting import settings
from app.modules.system.auth.controller import _clear_refresh_cookie, _set_refresh_cookie


def _cookie_header(response: JSONResponse) -> str:
    return response.headers.get("set-cookie", "")


def test_set_refresh_cookie_is_httponly_and_scoped() -> None:
    response = JSONResponse({"ok": True})
    _set_refresh_cookie(response, "refresh-value", remember=True)
    cookie = _cookie_header(response)
    assert f"{settings.REFRESH_COOKIE_NAME}=refresh-value" in cookie
    assert "HttpOnly" in cookie
    assert f"Path={settings.REFRESH_COOKIE_PATH}" in cookie
    assert "SameSite=lax" in cookie.casefold() or "samesite=lax" in cookie.casefold()


def test_clear_refresh_cookie_expires() -> None:
    response = JSONResponse({"ok": True})
    _clear_refresh_cookie(response)
    cookie = _cookie_header(response)
    assert "Max-Age=0" in cookie
    assert f"Path={settings.REFRESH_COOKIE_PATH}" in cookie


def test_refresh_cookie_secure_can_be_overridden(monkeypatch) -> None:
    from app.modules.system.auth import controller as auth_controller

    monkeypatch.setattr(auth_controller.settings, "REFRESH_COOKIE_SECURE", False)
    response = JSONResponse({"ok": True})
    _set_refresh_cookie(response, "value", remember=True)
    assert "Secure" not in _cookie_header(response)
