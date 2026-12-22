"""接口文档 openapi 地址回归测试。"""

import os

import httpx
import pytest

import main as main_module
from app import create_app
from app.common.enums import EnvironmentEnum
from app.config.setting import settings


@pytest.mark.parametrize("root_path", ["", "/api/v1"])
async def test_docs_use_relative_openapi_url(root_path: str) -> None:
    app = create_app()
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, root_path=root_path),
        base_url="http://localhost:8001",
    ) as client:
        docs = await client.get("/docs")
        redoc = await client.get("/redoc")
        assert docs.status_code == 200
        assert redoc.status_code == 200
        assert "url: 'openapi.json'" in docs.text
        assert "openapi.json" in redoc.text
        assert "/api/v1/openapi.json" not in docs.text
        assert (await client.get("/openapi.json")).status_code == 200


def test_uvicorn_uses_configured_root_path_in_all_envs(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}
    monkeypatch.setenv("ENVIRONMENT", os.environ.get("ENVIRONMENT", "dev"))
    monkeypatch.setattr(main_module.uvicorn, "run", lambda **kwargs: captured.update(kwargs))

    for env in (EnvironmentEnum.DEV, EnvironmentEnum.PROD):
        main_module.run(env)
        assert captured["root_path"] == settings.ROOT_PATH
