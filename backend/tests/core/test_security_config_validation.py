"""生产启动的 JWT 配置兜底：禁止默认/过短 HMAC 密钥，也不放松 RS256 强制要求。"""

from __future__ import annotations

import pytest

from app.config.setting import settings
from app.core import security

_DEFAULT_SECRET = "fastapiadmin-dev-secret-key-do-not-use-in-production"


def test_prod_rejects_default_hmac_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "prod")
    monkeypatch.setattr(settings, "JWT_REQUIRE_ASYMMETRIC", False)
    monkeypatch.setattr(settings, "SECRET_KEY", _DEFAULT_SECRET)

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        security.validate_jwt_configuration()


def test_prod_rejects_short_hmac_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "prod")
    monkeypatch.setattr(settings, "JWT_REQUIRE_ASYMMETRIC", False)
    monkeypatch.setattr(settings, "SECRET_KEY", "too-short")

    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        security.validate_jwt_configuration()


def test_prod_accepts_explicit_strong_hmac_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "prod")
    monkeypatch.setattr(settings, "JWT_REQUIRE_ASYMMETRIC", False)
    monkeypatch.setattr(settings, "SECRET_KEY", "a" * 32)

    security.validate_jwt_configuration()


def test_dev_keeps_local_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "dev")
    monkeypatch.setattr(settings, "JWT_REQUIRE_ASYMMETRIC", False)
    monkeypatch.setattr(settings, "SECRET_KEY", _DEFAULT_SECRET)

    security.validate_jwt_configuration()


def test_prod_asymmetric_still_requires_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "prod")
    monkeypatch.setattr(settings, "JWT_REQUIRE_ASYMMETRIC", True)
    monkeypatch.setattr(security, "_asymmetric_keys", lambda: ("", "", ""))

    with pytest.raises(RuntimeError, match="JWT_REQUIRE_ASYMMETRIC"):
        security.validate_jwt_configuration()
