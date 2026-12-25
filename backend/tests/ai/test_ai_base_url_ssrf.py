"""AI 模型 base_url 的 SSRF 防护回归测试。"""

from __future__ import annotations

import pytest

from app.config.setting import settings
from app.modules.ai.chat import service as mod
from app.modules.ai.chat.schema import AiModelConfigSchema, AiModelConfigUpdateSchema
from app.utils.ai_factory import AgnoFactory


def _config(base_url: str) -> AiModelConfigSchema:
    return AiModelConfigSchema(name="Demo", model_id="demo-model", base_url=base_url, api_key="sk-test")


async def test_create_model_config_rejects_internal_base_url() -> None:
    with pytest.raises(ValueError, match="不允许访问内网"):
        await mod.create_user_model_config(None, 1, _config("http://127.0.0.1:8080/v1"))  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="不允许访问内网"):
        await mod.create_user_model_config(None, 1, _config("http://169.254.169.254/latest"))  # type: ignore[arg-type]


async def test_update_model_config_rejects_internal_base_url() -> None:
    data = AiModelConfigUpdateSchema(
        name="Demo", model_id="demo-model", base_url="http://10.0.0.8:8000/v1", api_key=""
    )
    with pytest.raises(ValueError, match="不允许访问内网"):
        await mod.update_user_model_config(None, 1, "cfg-1", data)  # type: ignore[arg-type]


def test_build_model_rejects_internal_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", [])
    with pytest.raises(ValueError, match="不允许访问内网"):
        AgnoFactory().build_model({"base_url": "http://127.0.0.1:11434/v1", "api_key": "k", "model_id": "m"})


def test_build_model_allows_explicitly_allowlisted_local_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OUTBOUND_HTTP_ALLOWED_HOSTS", ["127.0.0.1"])
    model = AgnoFactory().build_model({"base_url": "http://127.0.0.1:11434/v1", "api_key": "k", "model_id": "m"})
    assert model is not None
