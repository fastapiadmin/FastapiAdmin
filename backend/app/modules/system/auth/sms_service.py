"""手机号短信验证码服务（阿里云短信）。"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import quote

import httpx
from redis.asyncio.client import Redis

from app.config.setting import settings
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.redis_crud import RedisCURD

_ALIYUN_ENDPOINT = "https://dysmsapi.aliyuncs.com/"
_CODE_PREFIX = "sms:code:"
_SEND_PREFIX = "sms:send:"
_DAILY_PREFIX = "sms:daily:"


def _percent_encode(value: Any) -> str:
    return quote(str(value), safe="~")


def _aliyun_signature(params: dict[str, str], secret: str) -> str:
    canonical = "&".join(f"{_percent_encode(k)}={_percent_encode(v)}" for k, v in sorted(params.items()))
    string_to_sign = f"GET&%2F&{_percent_encode(canonical)}"
    digest = hmac.new(f"{secret}&".encode(), string_to_sign.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


async def _aliyun_send(phone: str, code: str) -> None:
    ak = settings.SMS_ACCESS_KEY_ID
    secret = settings.SMS_ACCESS_KEY_SECRET
    sign_name = settings.SMS_SIGN_NAME
    template = settings.SMS_TEMPLATE_CODE
    if not (ak and secret and sign_name and template):
        raise CustomException(msg="短信服务未配置，请联系管理员")

    params = {
        "AccessKeyId": ak,
        "Action": "SendSms",
        "Format": "JSON",
        "PhoneNumbers": phone,
        "RegionId": "cn-hangzhou",
        "SignName": sign_name,
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": uuid.uuid4().hex,
        "SignatureVersion": "1.0",
        "TemplateCode": template,
        "TemplateParam": json.dumps({"code": code}, ensure_ascii=False),
        "Timestamp": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "Version": "2017-05-25",
    }
    params["Signature"] = _aliyun_signature(params, secret)
    try:
        async with httpx.AsyncClient(timeout=settings.HTTPX_DEFAULT_TIMEOUT) as client:
            response = await client.get(_ALIYUN_ENDPOINT, params=params)
            response.raise_for_status()
            payload = response.json()
    except CustomException:
        raise
    except Exception as exc:
        logger.error(f"阿里云短信发送失败: {exc}")
        raise CustomException(msg="短信发送失败，请稍后重试") from exc
    if payload.get("Code") != "OK":
        logger.error(f"阿里云短信返回错误: {payload}")
        raise CustomException(msg=payload.get("Message") or "短信发送失败")


class SmsService:
    """短信验证码发送与校验。"""

    @staticmethod
    def _validate_phone(phone: str) -> str:
        phone = phone.strip()
        if len(phone) != 11 or not phone.isdigit() or not phone.startswith("1"):
            raise CustomException(msg="手机号格式不正确")
        return phone

    @classmethod
    async def send_code(cls, redis: Redis, phone: str, client_ip: str | None) -> None:
        phone = cls._validate_phone(phone)
        crud = RedisCURD(redis)
        # 同手机号发送间隔
        if not await redis.set(
            name=f"{_SEND_PREFIX}{phone}",
            value="1",
            ex=settings.SMS_SEND_INTERVAL_SECONDS,
            nx=True,
        ):
            raise CustomException(msg=f"验证码发送过于频繁，请 {settings.SMS_SEND_INTERVAL_SECONDS} 秒后再试")
        # 单日上限
        day_key = f"{_DAILY_PREFIX}{phone}:{datetime.now().strftime('%Y%m%d')}"
        count = await redis.incr(day_key)
        if count == 1:
            await redis.expire(day_key, 86400)
        if count > settings.SMS_DAILY_LIMIT_PER_PHONE:
            raise CustomException(msg="今日验证码发送次数已达上限")

        code = f"{secrets.randbelow(1_000_000):06d}"
        await _aliyun_send(phone, code)
        await crud.set(
            f"{_CODE_PREFIX}{phone}",
            json.dumps({"code": code, "attempts": 0, "ip": client_ip or ""}),
            expire=settings.SMS_CODE_TTL_SECONDS,
        )

    @classmethod
    async def verify_code(cls, redis: Redis, phone: str, code: str) -> None:
        phone = cls._validate_phone(phone)
        crud = RedisCURD(redis)
        key = f"{_CODE_PREFIX}{phone}"
        raw = await crud.get(key)
        if not raw:
            raise CustomException(msg="验证码已过期，请重新获取")
        if isinstance(raw, bytes):
            raw = raw.decode()
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CustomException(msg="验证码状态异常，请重新获取") from exc
        attempts = int(payload.get("attempts", 0))
        if attempts >= settings.SMS_MAX_VERIFY_ATTEMPTS:
            await crud.delete(key)
            raise CustomException(msg="验证码错误次数过多，请重新获取")
        if not secrets.compare_digest(str(payload.get("code", "")), code):
            payload["attempts"] = attempts + 1
            await crud.set(key, json.dumps(payload), expire=settings.SMS_CODE_TTL_SECONDS)
            raise CustomException(msg="验证码错误")
        await crud.delete(key)
