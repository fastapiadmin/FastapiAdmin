"""工单数据权限回归：批量删除/批量更新/清空不能绕过 data scope（#584）。"""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import delete as sa_delete
from sqlalchemy import select, update

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.database import async_db_session
from app.modules.system.ticket.crud import TicketCRUD
from app.modules.system.ticket.model import TicketModel
from app.modules.system.ticket.service import TicketService
from app.modules.system.user.model import UserModel


async def _user(username: str) -> tuple[int, int | None]:
    async with async_db_session() as session:
        user = (await session.execute(select(UserModel).where(UserModel.username == username))).scalar_one()
        return user.id, user.dept_id


def _auth(user_id: int, dept_id: int | None, *, is_superuser: bool = False) -> AuthSchema:
    return AuthSchema(
        user=CoreUserSchema(id=user_id, username="scope-test", dept_id=dept_id, is_superuser=is_superuser)
    )


async def _seed(owner_id: int) -> int:
    tag = uuid4().hex[:10]
    async with async_db_session() as session, session.begin():
        row = TicketModel(title=f"scope-test-{tag}", created_id=owner_id)
        session.add(row)
        await session.flush()
        return row.id


async def _cleanup(ids: list[int]) -> None:
    async with async_db_session() as session, session.begin():
        await session.execute(sa_delete(TicketModel).where(TicketModel.id.in_(ids)))


async def _state(ids: list[int]) -> dict[int, tuple[bool, int | None]]:
    async with async_db_session() as session:
        rows = (await session.execute(select(TicketModel.id, TicketModel.is_deleted, TicketModel.deleted_id).where(TicketModel.id.in_(ids)))).all()
        return {row[0]: (row[1], row[2]) for row in rows}


async def test_delete_only_affects_own_tickets_for_self_scope(test_client: TestClient) -> None:
    user_id, dept_id = await _user("user")
    admin_id, _ = await _user("admin")
    mine = await _seed(user_id)
    other = await _seed(admin_id)
    ids = [mine, other]
    try:
        async with async_db_session() as session, session.begin():
            await TicketService(_auth(user_id, dept_id), session).delete([other])
            await TicketService(_auth(user_id, dept_id), session).delete([mine])

        state = await _state(ids)
        assert state[other][0] is False, "self 范围用户不应能删除他人数据"
        assert state[mine][0] is True, "本人数据仍应可删除"
    finally:
        await _cleanup(ids)


async def test_set_only_affects_own_tickets_for_self_scope(test_client: TestClient) -> None:
    user_id, dept_id = await _user("user")
    admin_id, _ = await _user("admin")
    mine = await _seed(user_id)
    other = await _seed(admin_id)
    ids = [mine, other]
    try:
        async with async_db_session() as session, session.begin():
            await TicketCRUD(_auth(user_id, dept_id), session).set(ids=ids, status=2)

        async with async_db_session() as session:
            rows = (await session.execute(select(TicketModel.id, TicketModel.status).where(TicketModel.id.in_(ids)))).all()
        status_by_id = {row[0]: row[1] for row in rows}
        assert status_by_id[mine] == 2
        assert status_by_id[other] == 0, "批量更新不能越过数据范围"
    finally:
        await _cleanup(ids)


async def test_clear_keeps_other_users_deleted_tickets_for_self_scope(test_client: TestClient) -> None:
    user_id, dept_id = await _user("user")
    admin_id, _ = await _user("admin")
    mine = await _seed(user_id)
    other = await _seed(admin_id)
    ids = [mine, other]
    try:
        async with async_db_session() as session, session.begin():
            await session.execute(
                update(TicketModel)
                .where(TicketModel.id.in_(ids))
                .values(is_deleted=True, deleted_time=datetime.now(UTC), deleted_id=None)
            )
            await TicketCRUD(_auth(user_id, dept_id), session).clear()

        state = await _state(ids)
        assert state[mine][1] == user_id, "本人已删记录应被回收站清空（记录 deleted_id）"
        assert state[other][1] is None, "回收站清空不能越过数据范围"
    finally:
        await _cleanup(ids)


async def test_superuser_delete_still_crosses_owner_boundary(test_client: TestClient) -> None:
    user_id, _ = await _user("user")
    admin_id, admin_dept_id = await _user("admin")
    ticket_id = await _seed(user_id)
    try:
        async with async_db_session() as session, session.begin():
            await TicketService(_auth(admin_id, admin_dept_id, is_superuser=True), session).delete([ticket_id])
        state = await _state([ticket_id])
        assert state[ticket_id][0] is True
    finally:
        await _cleanup([ticket_id])
