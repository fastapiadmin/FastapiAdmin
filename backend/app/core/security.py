import uuid
from datetime import datetime
from pathlib import Path

import jwt
from fastapi import Form, Request
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from fastapi.security.utils import get_authorization_scheme_param

from app.common.enums import RET, EnvironmentEnum
from app.config.setting import settings
from app.core.base_schema import JWTPayloadSchema
from app.core.exceptions import CustomException


class CustomOAuth2PasswordBearer(OAuth2PasswordBearer):
    """自定义OAuth2认证类,继承自OAuth2PasswordBearer"""

    def __init__(
        self,
        token_url: str,
        scheme_name: str | None = None,
        scopes: dict[str, str] | None = None,
        description: str | None = None,
        auto_error: bool = True,
    ) -> None:
        super().__init__(
            tokenUrl=token_url,
            scheme_name=scheme_name,
            scopes=scopes,
            description=description,
            auto_error=auto_error,
        )

    async def __call__(self, request: Request) -> str | None:
        """重写认证方法,校验token

        参数:
        - request (Request): FastAPI请求对象。

        返回:
        - str | None: 校验通过的token,如果校验失败则返回None。

        异常:
        - CustomException: 认证失败时抛出,状态码为401。
        """
        authorization = request.headers.get("Authorization")
        scheme, token = get_authorization_scheme_param(authorization)

        if not authorization or scheme.lower() != settings.TOKEN_TYPE.lower():
            if self.auto_error:
                raise CustomException(msg="认证失败,请登录后再试", code=RET.TOKEN_EXPIRED.code)
            return None
        return token


class CustomOAuth2PasswordRequestForm(OAuth2PasswordRequestForm):
    """自定义登录表单,扩展验证码等字段

    参数:
    - grant_type (str | None): 授权类型,默认值为None,正则表达式为'password'。
    - scope (str): 作用域,默认值为空字符串。
    - client_id (str | None): 客户端ID,默认值为None。
    - client_secret (str | None): 客户端密钥,默认值为None。
    - username (str): 用户名。
    - password (str): 密码。
    - captcha_key (str | None): 验证码键,默认值为空字符串。
    - captcha (str | None): 验证码值,默认值为空字符串。
    - login_type (str | None): 登录类型,默认值为"PC端",描述为"PC端 | 移动端"。
    """

    def __init__(
        self,
        grant_type: str | None = Form(default=None, pattern="password"),
        scope: str = Form(default=""),
        client_id: str | None = Form(default=None),
        client_secret: str | None = Form(default=None),
        username: str = Form(),
        password: str = Form(),
        captcha_key: str | None = Form(default=""),
        captcha: str | None = Form(default=""),
        login_type: str | None = Form(default="PC端", description="PC端 | 移动端"),
        remember: bool = Form(default=False, description="是否记住登录"),
    ) -> None:
        self.remember = remember
        super().__init__(
            grant_type=grant_type,
            scope=scope,
            client_id=client_id,
            client_secret=client_secret,
            username=username,
            password=password,
        )
        self.captcha_key = captcha_key
        self.captcha = captcha
        self.login_type = login_type


# OAuth2认证配置
OAuth2Schema = CustomOAuth2PasswordBearer(token_url="system/auth/login", description="认证")


def _read_pem(value: str, path: str) -> str:
    if path:
        try:
            return Path(path).read_text(encoding="utf-8")
        except OSError:
            return ""
    return value or ""


def validate_jwt_configuration() -> None:
    """生产启动校验：强制 RS256 密钥，或要求显式配置强 SECRET_KEY。"""
    if not settings.JWT_REQUIRE_ASYMMETRIC:
        if settings.ENVIRONMENT == EnvironmentEnum.PROD:
            secret = (settings.SECRET_KEY or "").strip()
            default_secret = type(settings).model_fields["SECRET_KEY"].default
            if len(secret) < 32 or secret == default_secret:
                raise RuntimeError(
                    "生产环境未启用 JWT_REQUIRE_ASYMMETRIC 时必须配置强 SECRET_KEY"
                    "（至少 32 位、不能使用默认值）；或启用 JWT_REQUIRE_ASYMMETRIC=True 并配置 RS256 密钥"
                )
        return
    private_key, public_key, _ = _asymmetric_keys()
    if not private_key or not public_key:
        raise RuntimeError(
            "JWT_REQUIRE_ASYMMETRIC=True 但未找到 RS256 私钥/公钥；"
            "请检查 JWT_PRIVATE_KEY_PATH / JWT_PUBLIC_KEY_PATH"
        )


def _asymmetric_keys() -> tuple[str, str, str]:
    """返回 (private_key, public_key, algorithm)；未配置时回退 HS256。"""
    private_key = _read_pem(getattr(settings, "JWT_PRIVATE_KEY", ""), settings.JWT_PRIVATE_KEY_PATH)
    public_key = _read_pem(getattr(settings, "JWT_PUBLIC_KEY", ""), settings.JWT_PUBLIC_KEY_PATH)
    if private_key and public_key and settings.JWT_ALGORITHM.upper() != "HS256":
        return private_key, public_key, settings.JWT_ALGORITHM.upper()
    return "", "", ""


def fill_payload(payload: JWTPayloadSchema) -> dict:
    payload_dict = payload.model_dump(exclude_none=False)
    # PyJWT 2.x 不支持 datetime 对象，需转为 Unix 时间戳
    if isinstance(payload_dict.get("exp"), datetime):
        payload_dict["exp"] = int(payload_dict["exp"].timestamp())
    if not payload_dict.get("jti"):
        payload_dict["jti"] = uuid.uuid4().hex
    return payload_dict


def create_access_token(payload: JWTPayloadSchema) -> str:
    """生成JWT访问令牌。配置非对称密钥时强制带 kid。"""
    payload_dict = fill_payload(payload)
    private_key, _public_key, algorithm = _asymmetric_keys()
    if private_key:
        return jwt.encode(
            payload=payload_dict,
            key=private_key,
            algorithm=algorithm,
            headers={"kid": settings.JWT_KEY_ID},
        )
    return jwt.encode(
        payload=payload_dict,
        key=settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )


def _decode_jwt(token: str, verify_exp: bool) -> dict:
    private_key, public_key, algorithm = _asymmetric_keys()
    options: dict = {}
    if not verify_exp:
        options["verify_exp"] = False

    if public_key:
        header = jwt.get_unverified_header(token)
        kid = header.get("kid")
        keys: list[tuple[str, str]] = []
        if settings.JWT_PREVIOUS_PUBLIC_KEY_PATH and settings.JWT_PREVIOUS_KEY_ID:
            previous = _read_pem("", settings.JWT_PREVIOUS_PUBLIC_KEY_PATH)
            if previous:
                keys.append((settings.JWT_PREVIOUS_KEY_ID, previous))
        keys.append((settings.JWT_KEY_ID, public_key))
        # 未知 kid 直接拒绝，避免拿错密钥反复尝试
        matched = [(expected, key) for expected, key in keys if not kid or kid == expected]
        for _expected, key in matched:
            try:
                return jwt.decode(
                    jwt=token,
                    key=key,
                    algorithms=[algorithm],
                    options=options,
                )
            except jwt.InvalidSignatureError:
                continue
        if not settings.JWT_ALLOW_LEGACY_HS256:
            raise jwt.InvalidSignatureError("unknown kid")
        # 迁移期：允许旧 HS256 token 继续验签
        return jwt.decode(
            jwt=token,
            key=settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options=options,
        )

    return jwt.decode(
        jwt=token,
        key=settings.SECRET_KEY,
        algorithms=[settings.ALGORITHM],
        options=options,
    )


def decode_access_token(token: str, verify_exp: bool = True) -> JWTPayloadSchema:
    """解析JWT访问令牌

    参数:
    - token (str): JWT访问令牌字符串。
    - verify_exp (bool): 是否校验 exp 声明。滑动续期场景设为 False，由 Redis session 决定有效期。

    返回:
    - JWTPayloadSchema: 解析后的JWT有效载荷,包含用户信息等。

    异常:
    - CustomException: 解析失败时抛出,状态码为401。
    """
    if not token:
        raise CustomException(msg="认证不存在,请重新登录", code=RET.TOKEN_EXPIRED.code)

    try:
        payload = _decode_jwt(token, verify_exp)
        online_user_info = payload.get("sub")
        if not online_user_info:
            raise CustomException(msg="无效认证,请重新登录", code=RET.TOKEN_EXPIRED.code)

        return JWTPayloadSchema(**payload)

    except (jwt.InvalidSignatureError, jwt.DecodeError):
        raise CustomException(msg="无效认证,请重新登录", code=RET.TOKEN_EXPIRED.code)

    except jwt.ExpiredSignatureError:
        raise CustomException(msg="认证已过期,请重新登录", code=RET.TOKEN_EXPIRED.code)

    except jwt.InvalidTokenError:
        raise CustomException(msg="token已失效,请重新登录", code=RET.TOKEN_EXPIRED.code)
