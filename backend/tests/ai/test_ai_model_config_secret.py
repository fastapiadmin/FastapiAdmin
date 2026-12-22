"""模型配置密钥脱敏、编辑保留密钥与探测复用已存配置的回归测试。"""

from __future__ import annotations

from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.core.exceptions import CustomException
from app.modules.ai.chat import service as mod
from app.modules.ai.chat.schema import (
    AiModelConfigListResponse,
    AiModelConfigSchema,
    AiModelConfigUpdateSchema,
    AiModelProbeSchema,
    AiModelTestSchema,
)


def _raw_config(**overrides: object) -> dict[str, object]:
    item: dict[str, object] = {
        "id": "cfg-1",
        "name": "Demo",
        "base_url": "https://api.example.com/v1",
        "api_key": "sk-secret",
        "model_id": "demo-model",
        "temperature": 0.7,
        "max_tokens": None,
        "top_p": None,
        "created_time": "2026-12-21 21:00:00",
    }
    item.update(overrides)
    return item


async def test_model_config_list_does_not_expose_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    async def list_configs(redis: object, user_id: int) -> list[dict[str, object]]:
        return [_raw_config(), _raw_config(id="cfg-2", name="No key", api_key="")]

    async def active_id(redis: object, user_id: int) -> str:
        return "cfg-1"

    monkeypatch.setattr(mod, "list_user_model_configs", list_configs)
    monkeypatch.setattr(mod, "get_active_model_id", active_id)
    service = mod.AiModelConfigService(SimpleNamespace(user=SimpleNamespace(id=1)), object())

    result = await service.list_configs()

    first = result["items"][0]
    assert first["has_api_key"] is True
    assert "api_key" not in first
    assert result["items"][1]["has_api_key"] is False
    assert "sk-secret" not in str(result)

    validated = AiModelConfigListResponse.model_validate(result)
    assert validated.items[0].has_api_key is True
    assert not hasattr(validated.items[0], "api_key")


async def test_model_config_write_responses_do_not_expose_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    async def create_config(redis: object, user_id: int, config: object) -> dict[str, object]:
        return _raw_config(id="new")

    async def update_config(redis: object, user_id: int, config_id: str, config: object) -> dict[str, object]:
        return _raw_config(id=config_id)

    monkeypatch.setattr(mod, "create_user_model_config", create_config)
    monkeypatch.setattr(mod, "update_user_model_config", update_config)
    service = mod.AiModelConfigService(SimpleNamespace(user=SimpleNamespace(id=1)), object())

    created = await service.create(
        AiModelConfigSchema(name="Demo", model_id="demo-model", base_url="https://api.example.com/v1", api_key="sk-secret")
    )
    updated = await service.update(
        "cfg-1",
        AiModelConfigUpdateSchema(
            name="Demo2", model_id="demo-model", base_url="https://api.example.com/v1", api_key=""
        ),
    )

    assert "api_key" not in created and created["has_api_key"] is True
    assert "api_key" not in updated and updated["has_api_key"] is True


async def test_update_model_config_blank_key_keeps_existing_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    @asynccontextmanager
    async def lock(redis: object, user_id: int):
        yield

    class Store:
        def __init__(self) -> None:
            self.d: dict[str, str] = {}

        async def get(self, key: str) -> str | None:
            return self.d.get(key)

        async def set(self, key: str, value: str, expire: int | None = None) -> bool:
            self.d[key] = value
            return True

        async def delete(self, key: str) -> bool:
            self.d.pop(key, None)
            return True

    monkeypatch.setattr(mod, "_model_config_lock", lock)
    store = Store()
    monkeypatch.setattr(mod, "RedisCURD", lambda redis: store)
    monkeypatch.setattr(mod, "_seal_item", lambda item: item)

    created = await mod.create_user_model_config(
        None,  # type: ignore[arg-type]
        1,
        AiModelConfigSchema(name="Demo", model_id="demo-model", base_url="https://api.example.com/v1", api_key="sk-old"),
    )

    kept = await mod.update_user_model_config(
        None,  # type: ignore[arg-type]
        1,
        created["id"],
        AiModelConfigUpdateSchema(
            name="Renamed", model_id="demo-model", base_url="https://api.example.com/v1", api_key=""
        ),
    )

    assert kept is not None
    assert kept["api_key"] == "sk-old"
    assert (await mod.list_user_model_configs(None, 1))[0]["api_key"] == "sk-old"  # type: ignore[arg-type]

    replaced = await mod.update_user_model_config(
        None,  # type: ignore[arg-type]
        1,
        created["id"],
        AiModelConfigUpdateSchema(
            name="Renamed", model_id="demo-model", base_url="https://api.example.com/v1", api_key=" sk-new "
        ),
    )
    assert replaced is not None and replaced["api_key"] == "sk-new"


async def test_resolve_probe_api_key_uses_current_users_saved_config(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[object, int]] = []

    async def list_configs(redis: object, user_id: int) -> list[dict[str, object]]:
        calls.append((redis, user_id))
        return [_raw_config()]

    monkeypatch.setattr(mod, "list_user_model_configs", list_configs)
    redis = object()

    assert await mod.resolve_probe_api_key(redis, 1, api_key=None, config_id="cfg-1") == "sk-secret"
    assert await mod.resolve_probe_api_key(redis, 1, api_key="sk-typed", config_id="cfg-1") == "sk-typed"
    assert calls == [(redis, 1)]

    with pytest.raises(CustomException, match="不存在"):
        await mod.resolve_probe_api_key(redis, 1, api_key=None, config_id="other")
    with pytest.raises(CustomException, match="API Key 不能为空"):
        await mod.resolve_probe_api_key(redis, 1, api_key=None, config_id=None)


def test_probe_schemas_accept_config_id_instead_of_api_key() -> None:
    probe = AiModelProbeSchema(base_url="https://api.example.com/v1", config_id="cfg-1")
    test = AiModelTestSchema(
        base_url="https://api.example.com/v1", model_id="demo-model", config_id="cfg-1"
    )

    assert probe.api_key is None
    assert test.api_key is None
    assert AiModelProbeSchema(base_url="https://api.example.com/v1", api_key="sk-x").api_key == "sk-x"
    assert AiModelConfigUpdateSchema(
        name="Demo", model_id="demo-model", base_url="https://api.example.com/v1"
    ).api_key is None

    with pytest.raises(ValidationError):
        AiModelProbeSchema(base_url="https://api.example.com/v1")
    with pytest.raises(ValidationError):
        AiModelProbeSchema(base_url="https://api.example.com/v1", api_key="   ")
    with pytest.raises(ValidationError):
        AiModelTestSchema(base_url="https://api.example.com/v1", model_id="demo-model", api_key="  ")
