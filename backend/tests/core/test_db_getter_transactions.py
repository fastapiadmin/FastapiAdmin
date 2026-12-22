"""请求级会话要允许显式提交后继续写入，并在正常返回时提交剩余事务。"""

from __future__ import annotations

from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

import app.core.dependencies as dependencies_module
from app.core.dependencies import db_getter


@pytest.mark.asyncio
async def test_db_getter_allows_explicit_commit_then_more_writes(tmp_path, monkeypatch) -> None:
    engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'db_getter.db'}")
    session_factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"))

    monkeypatch.setattr(dependencies_module, "async_db_session", session_factory)
    app = FastAPI()

    @app.post("/commit-then-write")
    async def commit_then_write(db: Annotated[AsyncSession, Depends(db_getter)]) -> dict[str, bool]:
        await db.execute(text("INSERT INTO items (name) VALUES ('first')"))
        await db.commit()
        await db.execute(text("INSERT INTO items (name) VALUES ('second')"))
        await db.flush()
        return {"ok": True}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.post("/commit-then-write")

    assert response.status_code == 200, response.text
    async with session_factory() as session:
        names = (await session.execute(text("SELECT name FROM items ORDER BY id"))).scalars().all()
    assert names == ["first", "second"]
    await engine.dispose()
