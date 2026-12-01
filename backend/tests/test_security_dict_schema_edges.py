"""JWT 解析/字典 schema 错误分支。"""

from __future__ import annotations

from types import SimpleNamespace

import jwt
import pytest

from app.core.exceptions import CustomException
import app.core.security as S


def test_decode_token_edges(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(CustomException):
        S.decode_access_token("")
    def bad(*a, **k): raise jwt.DecodeError("x")
    monkeypatch.setattr(S.jwt, "decode", bad)
    with pytest.raises(CustomException):
        S.decode_access_token("x")
    class Expired(jwt.ExpiredSignatureError): pass
    def expired(*a, **k): raise Expired()
    monkeypatch.setattr(S.jwt, "decode", expired)
    with pytest.raises(CustomException):
        S.decode_access_token("x")
    def invalid(*a, **k): raise jwt.InvalidTokenError("x")
    monkeypatch.setattr(S.jwt, "decode", invalid)
    with pytest.raises(CustomException):
        S.decode_access_token("x")
    monkeypatch.setattr(S.jwt, "decode", lambda *a, **k: {"sub": ""})
    with pytest.raises(CustomException):
        S.decode_access_token("x")


def test_oauth2_scheme_no_auto_error() -> None:
    scheme = S.CustomOAuth2PasswordBearer(token_url="x", auto_error=False)
    import asyncio
    req = SimpleNamespace(headers={})
    assert asyncio.run(scheme(req)) is None


def test_dict_schema_errors() -> None:
    from app.modules.system.dict.schema import DictDataCreateSchema, DictTypeCreateSchema
    with pytest.raises(Exception):
        DictTypeCreateSchema(dict_name=" ", dict_type="a")
    with pytest.raises(Exception):
        DictTypeCreateSchema(dict_name="a", dict_type=" ")
    with pytest.raises(Exception):
        DictTypeCreateSchema(dict_name="a", dict_type="1bad")
    with pytest.raises(Exception):
        DictDataCreateSchema(dict_label=" ", dict_value="1", dict_type="a", dict_type_id=1)
    with pytest.raises(Exception):
        DictDataCreateSchema(dict_label="a", dict_value=" ", dict_type="a", dict_type_id=1)
    with pytest.raises(Exception):
        DictDataCreateSchema(dict_label="a", dict_value="1", dict_type=" ", dict_type_id=1)
    with pytest.raises(Exception):
        DictDataCreateSchema(dict_label="a", dict_value="1", dict_type="a", dict_type_id=0)


def test_rs256_kid_and_previous_key(monkeypatch: pytest.MonkeyPatch, tmp_path) -> None:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from datetime import UTC, datetime, timedelta

    def pair():
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        private = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode()
        public = key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode()
        return private, public

    old_private, old_public = pair()
    new_private, new_public = pair()
    monkeypatch.setattr(S.settings, "JWT_PRIVATE_KEY", new_private)
    monkeypatch.setattr(S.settings, "JWT_PUBLIC_KEY", new_public)
    monkeypatch.setattr(S.settings, "JWT_ALGORITHM", "RS256")
    monkeypatch.setattr(S.settings, "JWT_KEY_ID", "v2")
    monkeypatch.setattr(S.settings, "JWT_PREVIOUS_KEY_ID", "v1")
    old_public_path = tmp_path / "old_public.pem"
    old_public_path.write_text(old_public, encoding="utf-8")
    monkeypatch.setattr(S.settings, "JWT_PREVIOUS_PUBLIC_KEY_PATH", str(old_public_path))

    token = S.create_access_token(
        S.JWTPayloadSchema(sub="s1", exp=datetime.now(UTC) + timedelta(minutes=5))
    )
    assert S.jwt.get_unverified_header(token)["kid"] == "v2"
    assert S.decode_access_token(token).sub == "s1"

    old_token = S.jwt.encode(
        {"sub": "s0", "is_refresh": False, "exp": int((datetime.now(UTC) + timedelta(minutes=5)).timestamp())},
        old_private,
        algorithm="RS256",
        headers={"kid": "v1"},
    )
    assert S.decode_access_token(old_token).sub == "s0"
