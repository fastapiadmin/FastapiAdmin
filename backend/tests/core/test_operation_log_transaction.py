"""操作日志必须与业务共享请求事务，避免 SQLite 写锁互等和审计先于业务提交。"""

from __future__ import annotations

import time
from typing import Annotated

import pytest
from fastapi import APIRouter, Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.core.dependencies as dependencies_module
import app.core.router_class as router_class_module
from app.core.dependencies import db_getter
from app.core.router_class import OperationLogRoute
from app.modules.system.log.model import OperationLogModel


def _build_app() -> FastAPI:
    app = FastAPI()
    router = APIRouter(route_class=OperationLogRoute)

    @router.post("/write")
    async def write(db: Annotated[AsyncSession, Depends(db_getter)]) -> dict[str, bool]:
        db.add(OperationLogModel(username="biz", request_path="/business-row", request_method="POST", response_code=200))
        await db.flush()  # 真实写接口通常在返回前已写出 SQL，此时请求连接持有写锁
        return {"ok": True}

    app.include_router(router)
    return app


@pytest.mark.asyncio
async def test_operation_log_shares_request_transaction(tmp_path, monkeypatch) -> None:
    engine = create_async_engine(
        f"sqlite+aiosqlite:///{tmp_path / 'operation_log.db'}",
        connect_args={"timeout": 0.2},
    )
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.run_sync(lambda sync_conn: OperationLogModel.__table__.create(sync_conn))

    monkeypatch.setattr(dependencies_module, "async_db_session", session_factory)
    monkeypatch.setattr(router_class_module, "async_db_session", session_factory)

    app = _build_app()
    started = time.perf_counter()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/write", json={"a": 1})
    elapsed = time.perf_counter() - started

    assert response.status_code == 200, response.text
    # 旧实现会等满 SQLite 写锁超时，然后丢弃操作日志；现在应在同一事务内原子落库。
    assert elapsed < 1.0, f"写请求被操作日志拖慢：{elapsed:.2f}s"
    async with session_factory() as session:
        paths = (
            await session.execute(select(OperationLogModel.request_path).order_by(OperationLogModel.id))
        ).scalars().all()
    assert paths == ["/business-row", "/write"]
    await engine.dispose()
