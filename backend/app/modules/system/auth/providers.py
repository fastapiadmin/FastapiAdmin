"""第三方 OAuth 渠道实现。

Provider 只负责平台差异；登录/绑定编排仍在 oauth_service。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlencode

from app.core.exceptions import CustomException


def _service() -> Any:
    # 延迟导入避免 providers <-> oauth_service 的模块级循环。
    from app.modules.system.auth import oauth_service

    return oauth_service


@dataclass(frozen=True)
class OAuthIdentity:
    """第三方平台返回的稳定身份。"""

    unique_id: str
    display_name: str


class OAuthProviderClient(ABC):
    """第三方 OAuth 渠道契约；调用方只依赖该接口。"""

    name: str

    def credentials(self) -> tuple[str, str]:
        return _service()._require_credentials(self.name)  # type: ignore[arg-type]

    @abstractmethod
    def authorize_url(self, callback_url: str, state: str) -> str:
        """返回第三方授权页地址。"""

    @abstractmethod
    async def authenticate(self, code: str, callback_url: str) -> OAuthIdentity:
        """用授权码换取令牌并解析用户身份。"""


class GithubProvider(OAuthProviderClient):
    name = "github"

    def authorize_url(self, callback_url: str, state: str) -> str:
        client_id, _ = self.credentials()
        return "https://github.com/login/oauth/authorize?" + urlencode(
            {
                "client_id": client_id,
                "redirect_uri": callback_url,
                "scope": "user:email",
                "state": state,
                # GitHub 支持该标准参数：即使已授权过，也强制显示账号选择页。
                "prompt": "select_account",
            }
        )

    async def authenticate(self, code: str, callback_url: str) -> OAuthIdentity:
        service = _service()
        client_id, client_secret = self.credentials()
        access = await service.exchange_github_token(client_id, client_secret, code, callback_url)
        uid, _login, name, _email = await service.fetch_github_profile(access)
        return OAuthIdentity(uid, name)


class GiteeProvider(OAuthProviderClient):
    name = "gitee"

    def authorize_url(self, callback_url: str, state: str) -> str:
        client_id, _ = self.credentials()
        return "https://gitee.com/oauth/authorize?" + urlencode(
            {
                "client_id": client_id,
                "redirect_uri": callback_url,
                "response_type": "code",
                "scope": "user_info",
                "state": state,
            }
        )

    async def authenticate(self, code: str, callback_url: str) -> OAuthIdentity:
        service = _service()
        client_id, client_secret = self.credentials()
        access = await service.exchange_gitee_token(client_id, client_secret, code, callback_url)
        uid, _login, name, _email = await service.fetch_gitee_profile(access)
        return OAuthIdentity(uid, name)


class WechatProvider(OAuthProviderClient):
    name = "wechat"

    def authorize_url(self, callback_url: str, state: str) -> str:
        app_id, _ = self.credentials()
        return (
            "https://open.weixin.qq.com/connect/qrconnect?"
            + urlencode(
                {
                    "appid": app_id,
                    "redirect_uri": callback_url,
                    "response_type": "code",
                    "scope": "snsapi_login",
                    "state": state,
                }
            )
            + "#wechat_redirect"
        )

    async def authenticate(self, code: str, callback_url: str) -> OAuthIdentity:
        service = _service()
        app_id, secret = self.credentials()
        access, openid = await service.exchange_wechat_token(app_id, secret, code)
        uid, name = await service.fetch_wechat_profile(access, openid)
        return OAuthIdentity(uid, name)


class QqProvider(OAuthProviderClient):
    name = "qq"

    def authorize_url(self, callback_url: str, state: str) -> str:
        client_id, _ = self.credentials()
        return "https://graph.qq.com/oauth2.0/authorize?" + urlencode(
            {
                "response_type": "code",
                "client_id": client_id,
                "redirect_uri": callback_url,
                "state": state,
                "scope": "get_user_info",
            }
        )

    async def authenticate(self, code: str, callback_url: str) -> OAuthIdentity:
        service = _service()
        client_id, client_secret = self.credentials()
        access, openid = await service.exchange_qq_token(client_id, client_secret, code, callback_url)
        uid, name = await service.fetch_qq_profile(access, client_id, openid)
        return OAuthIdentity(uid, name)


_PROVIDERS: dict[str, OAuthProviderClient] = {
    provider.name: provider
    for provider in (GithubProvider(), GiteeProvider(), WechatProvider(), QqProvider())
}


def get_provider(provider: str) -> OAuthProviderClient:
    """按名称获取 OAuth 渠道实现。"""
    client = _PROVIDERS.get(provider)
    if client is None:
        raise CustomException(msg="不支持的 OAuth 渠道")
    return client
