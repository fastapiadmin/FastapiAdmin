"""流程编排调用 AI 团队时的请求上下文。"""

from contextvars import ContextVar, Token
from typing import Any

_auth: ContextVar[Any | None] = ContextVar("ai_team_execution_auth", default=None)


def set_execution_auth(auth: Any) -> Token:
    return _auth.set(auth)


def reset_execution_auth(token: Token) -> None:
    _auth.reset(token)


def get_execution_auth() -> Any | None:
    return _auth.get()
