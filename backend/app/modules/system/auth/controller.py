import base64
from typing import Annotated, Any

from fastapi import APIRouter, Body, Depends, Path, Query, Request, Security
from fastapi.responses import JSONResponse, RedirectResponse
from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import ErrorResponse, RedirectContentResponse, ResponseSchema, SuccessResponse
from app.config.setting import settings
from app.core.base_schema import AuthSchema, JWTOutSchema
from app.core.dependencies import db_getter, get_current_user, redis_getter
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.router_class import OperationLogRoute
from app.core.security import CustomOAuth2PasswordRequestForm

from .identity_service import IdentityService
from .oauth_service import OAuthProvider, finish_oauth_login, start_oauth_bind, start_oauth_login
from .schema import (
    CaptchaOutSchema,
    PhoneBindSchema,
    PhoneBindSendSchema,
    SmsLoginSchema,
    SmsSendSchema,
    LoginOutSchema,
    SliderCompleteOutSchema,
    SliderCompleteSchema,
    WxLoginSchema,
    WxPhoneLoginSchema,
    WxQrCodeOutSchema,
    WxQrCodeSchema,
)
from .service import (
    CaptchaService,
    LoginService,
    _write_login_log,
    auto_register_login_user,
    sanitize_login_name,
)
from .sms_service import SmsService
from .wx_mini_service import get_qrcode, wx_mini_login, wx_mini_phone_login

AuthRouter = APIRouter(route_class=OperationLogRoute, prefix="/auth", tags=["认证授权"])


def _refresh_cookie_secure() -> bool:
    """Cookie Secure：显式配置优先；未配置时生产默认 true。"""
    if settings.REFRESH_COOKIE_SECURE is not None:
        return settings.REFRESH_COOKIE_SECURE
    return settings.ENVIRONMENT.value == "prod"


def _set_refresh_cookie(response: JSONResponse, refresh_token: str, *, remember: bool = True) -> None:
    """Web 端 refresh token 只写 HttpOnly Cookie；body 仍返回给 H5 兼容。"""
    response.set_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_SECONDS if remember else None,
        httponly=True,
        secure=_refresh_cookie_secure(),
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        domain=settings.REFRESH_COOKIE_DOMAIN or None,
        path=settings.REFRESH_COOKIE_PATH,
    )


def _clear_refresh_cookie(response: JSONResponse) -> None:
    response.delete_cookie(
        key=settings.REFRESH_COOKIE_NAME,
        path=settings.REFRESH_COOKIE_PATH,
        secure=_refresh_cookie_secure(),
        samesite=settings.REFRESH_COOKIE_SAMESITE,
        domain=settings.REFRESH_COOKIE_DOMAIN or None,
    )


@AuthRouter.post("/login", summary="登录", response_model=LoginOutSchema)
async def login_for_access_token_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    login_form: Annotated[CustomOAuth2PasswordRequestForm, Depends()],
) -> JSONResponse | LoginOutSchema:
    login_result: LoginOutSchema = await LoginService.authenticate_user(request=request, redis=redis, login_form=login_form, db=db)

    logger.info(f"用户{login_form.username}登录成功")

    if settings.DOCS_URL in request.headers.get("referer", ""):
        return login_result
    refresh_token = login_result.refresh_token
    response_data = login_result
    if request.headers.get("X-Auth-Client") == "web":
        # Web 只通过 HttpOnly Cookie 持有 refresh token，JSON 不回传
        response_data = login_result.model_copy(update={"refresh_token": ""})
    response = SuccessResponse(data=response_data, msg="登录成功")
    _set_refresh_cookie(response, refresh_token, remember=login_form.remember)
    return response


@AuthRouter.get("/oauth/{provider}/bind-url", summary="获取第三方账号绑定地址")
async def oauth_bind_url_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    auth: Annotated[AuthSchema, Security(get_current_user)],
    provider: Annotated[OAuthProvider, Path(description="wechat | qq | github | gitee")],
    redirect_uri: Annotated[str, Query(description="绑定完成后返回的前端地址")],
) -> JSONResponse:
    url = await start_oauth_bind(
        request=request,
        redis=redis,
        provider=provider,
        user_id=int(auth.user.id or 0),
        redirect_uri=redirect_uri,
    )
    return SuccessResponse(data={"url": url}, msg="获取绑定地址成功")


@AuthRouter.get("/identities", summary="当前用户登录身份列表")
async def identities_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    return SuccessResponse(data=await IdentityService.list_identities(auth, db), msg="获取身份列表成功")


@AuthRouter.delete("/identities/{identity_id}", summary="解绑当前用户登录身份")
async def unbind_identity_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    identity_id: Annotated[int, Path(ge=1)],
) -> JSONResponse:
    await IdentityService.unbind_identity(auth, db, identity_id)
    return SuccessResponse(msg="解绑成功")


@AuthRouter.post("/identities/phone/send", summary="绑定手机号发送验证码")
async def send_phone_bind_code_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    redis: Annotated[Redis, Depends(redis_getter)],
    body: Annotated[PhoneBindSendSchema, Body(description="手机号")],
) -> JSONResponse:
    await IdentityService.send_phone_bind_code(auth, db, redis, body.phone)
    return SuccessResponse(msg="验证码已发送")


@AuthRouter.post("/identities/phone/bind", summary="绑定手机号")
async def bind_phone_controller(
    auth: Annotated[AuthSchema, Security(get_current_user)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    redis: Annotated[Redis, Depends(redis_getter)],
    body: Annotated[PhoneBindSchema, Body(description="手机号 + 验证码")],
) -> JSONResponse:
    await IdentityService.bind_phone(auth, db, redis, body.phone, body.code)
    return SuccessResponse(msg="手机号绑定成功")


@AuthRouter.post("/sms/send", summary="发送手机验证码", response_model=ResponseSchema[None])
async def send_sms_code_controller(
    body: Annotated[SmsSendSchema, Body(description="手机号")],
    redis: Annotated[Redis, Depends(redis_getter)],
    request: Request,
) -> JSONResponse:
    await SmsService.send_code(redis=redis, phone=body.phone, client_ip=request.client.host if request.client else None)
    return SuccessResponse(msg="验证码已发送")


@AuthRouter.post("/sms/login", summary="手机验证码登录", response_model=ResponseSchema[LoginOutSchema])
async def sms_login_controller(
    body: Annotated[SmsLoginSchema, Body(description="手机号 + 验证码")],
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    db: Annotated[AsyncSession, Depends(db_getter)],
) -> JSONResponse:
    from app.core.base_schema import AuthSchema
    from app.modules.system.user.crud import UserCRUD

    await SmsService.verify_code(redis=redis, phone=body.phone, code=body.code)
    user = await UserCRUD(AuthSchema(), db).get(mobile=body.phone)
    if user is None:
        user = await auto_register_login_user(
            db=db,
            username=sanitize_login_name(f"sms_{body.phone}"),
            display_name=f"用户{body.phone[-4:]}",
            mobile=body.phone,
            fail_msg="手机号自动注册失败",
        )
    user = await LoginService.prepare_user_for_login(db=db, user=user)
    token = await LoginService.create_token(
        request=request, redis=redis, user=user, login_type="sms"
    )
    await _write_login_log(
        username=getattr(user, "username", str(user)),
        status=1,
        login_ip=request.client.host if request.client else None,
        msg="手机验证码登录成功",
    )
    result = LoginService.build_login_out(token=token, user=user, with_mobile=True)
    response_data = result
    if request.headers.get("X-Auth-Client") == "web":
        response_data = result.model_copy(update={"refresh_token": ""})
    response = SuccessResponse(data=response_data, msg="登录成功")
    _set_refresh_cookie(response, result.refresh_token, remember=True)
    return response


@AuthRouter.post("/token/refresh", summary="刷新token", response_model=ResponseSchema[JWTOutSchema])
async def get_new_token_controller(
    request: Request,
    db: Annotated[AsyncSession, Depends(db_getter)],
    redis: Annotated[Redis, Depends(redis_getter)],
    payload: Annotated[str | None, Body(description="刷新token参数（H5 兼容；Web 使用 HttpOnly Cookie）")] = None,
) -> JSONResponse:
    refresh_token = payload or request.cookies.get(settings.REFRESH_COOKIE_NAME)
    if not refresh_token:
        from app.core.exceptions import CustomException

        raise CustomException(msg="刷新凭证不存在，请重新登录")
    new_token: JWTOutSchema = await LoginService.refresh_token(db=db, redis=redis, refresh_token=refresh_token)
    response_data = new_token
    if request.headers.get("X-Auth-Client") == "web":
        response_data = new_token.model_copy(update={"refresh_token": ""})
    response = SuccessResponse(data=response_data, msg="刷新成功")
    _set_refresh_cookie(response, new_token.refresh_token, remember=True)
    return response


@AuthRouter.get("/captcha/get", summary="获取验证码", response_model=ResponseSchema[CaptchaOutSchema])
async def get_captcha_for_login_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
) -> JSONResponse:
    captcha: CaptchaOutSchema = await CaptchaService.get_captcha(redis=redis, request=request)
    return SuccessResponse(data=captcha, msg="获取验证码成功")


@AuthRouter.post("/captcha/slider/complete", summary="滑块验证完成", response_model=ResponseSchema[SliderCompleteOutSchema])
async def slider_complete_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    body: Annotated[SliderCompleteSchema, Body(description="滑块验证参数")],
) -> JSONResponse:
    result: dict[str, Any] = await CaptchaService.slider_complete(redis=redis, request=request, captcha_key=body.captcha_key, position=body.position)
    return SuccessResponse(data=result, msg="滑块验证成功")


@AuthRouter.post("/logout", summary="退出登录", response_model=ResponseSchema[None], dependencies=[Depends(get_current_user)])
async def logout_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    payload: Annotated[str | None, Body(description="退出登录参数（H5 兼容）")] = None,
) -> JSONResponse:
    token = (
        payload
        or request.cookies.get(settings.REFRESH_COOKIE_NAME)
        or request.headers.get("Authorization", "").removeprefix("Bearer ").strip()
    )
    if token and await LoginService.logout(redis=redis, token=token):
        logger.info("退出成功")
        response = SuccessResponse(msg="退出成功")
        _clear_refresh_cookie(response)
        return response
    response = ErrorResponse(msg="退出失败")
    _clear_refresh_cookie(response)
    return response


@AuthRouter.get("/oauth/{provider}/login", summary="第三方OAuth跳转")
async def oauth_login_redirect_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    provider: Annotated[OAuthProvider, Path(description="wechat | qq | github | gitee")],
    redirect_uri: Annotated[str | None, Query(description="OAuth 完成后浏览器回到的前端登录页完整 URL")] = None,
) -> RedirectResponse:
    """跳转第三方授权页；入参缺失或渠道密钥未配置时自动降级为错误重定向。"""
    url: str = await start_oauth_login(
        request=request,
        redis=redis,
        provider=provider,
        redirect_uri=redirect_uri,
    )
    return RedirectContentResponse(url, 302)


@AuthRouter.get("/oauth/{provider}/callback", summary="第三方OAuth回调", include_in_schema=False)
async def oauth_callback_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    provider: Annotated[OAuthProvider, Path(description="wechat | qq | github | gitee")],
    code: Annotated[str | None, Query(description="OAuth 授权码")] = None,
    state: Annotated[str | None, Query(description="OAuth 状态参数")] = None,
) -> RedirectResponse:
    """处理第三方平台回调并回跳前端登录页（成功携带令牌 / 失败携带原因）。"""
    refresh_holder: dict[str, str] = {}
    url: str = await finish_oauth_login(
        request=request,
        redis=redis,
        db=db,
        provider=provider,
        code=code,
        state=state,
        on_token=lambda token: refresh_holder.update(refresh=token),
    )
    response = RedirectContentResponse(url, 302)
    if refresh_holder.get("refresh"):
        _set_refresh_cookie(response, refresh_holder["refresh"], remember=True)
    return response


# =================================================== #
# *************** 微信小程序登录端点 ***************** #
# =================================================== #


@AuthRouter.post("/wx-login", summary="微信小程序登录", response_model=ResponseSchema[LoginOutSchema])
async def wx_mini_login_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    body: Annotated[WxLoginSchema, Body(description="微信小程序登录参数")],
) -> JSONResponse:
    """微信小程序登录：前端 uni.login 的 code 换取 openid 后签发 JWT。"""
    result: LoginOutSchema = await wx_mini_login(
        request=request,
        redis=redis,
        db=db,
        code=body.code,
        nickname=body.nickname,
        avatar=body.avatar,
    )
    return SuccessResponse(data=result, msg="登录成功")


@AuthRouter.post("/wx-phone-login", summary="微信小程序手机号登录", response_model=ResponseSchema[LoginOutSchema])
async def wx_mini_phone_login_controller(
    request: Request,
    redis: Annotated[Redis, Depends(redis_getter)],
    db: Annotated[AsyncSession, Depends(db_getter)],
    body: Annotated[WxPhoneLoginSchema, Body(description="微信小程序手机号登录参数")],
) -> JSONResponse:
    """微信小程序手机号登录：getPhoneNumber 回调的 code 换取手机号后签发 JWT。"""
    result: LoginOutSchema = await wx_mini_phone_login(
        request=request,
        redis=redis,
        db=db,
        code=body.code,
    )
    return SuccessResponse(data=result, msg="登录成功")


@AuthRouter.post("/wx-qrcode/generate", summary="生成小程序码", response_model=ResponseSchema[WxQrCodeOutSchema])
async def wx_qrcode_generate_controller(
    redis: Annotated[Redis, Depends(redis_getter)],
    body: Annotated[WxQrCodeSchema, Body(description="小程序码生成参数")],
) -> JSONResponse:
    """生成无限制小程序码。

    调用微信 getwxacodeunlimit 接口生成小程序码图片，
    返回 base64 编码的图片数据，前端可直接用于 Canvas 绘制或显示。
    """
    image_bytes: bytes = await get_qrcode(
        redis=redis,
        scene=body.scene,
        page=body.page,
        width=body.width,
    )

    # 转 base64 data URI，前端可直接作为图片 src 使用
    b64: str = base64.b64encode(image_bytes).decode("utf-8")
    data_uri: str = f"data:image/png;base64,{b64}"

    return SuccessResponse(
        data=WxQrCodeOutSchema(url=data_uri),
        msg="生成成功",
    )
