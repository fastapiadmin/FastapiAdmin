"""审批模板：字段规范化与审批链解析。"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.database import async_db_session
from app.core.exceptions import CustomException
from app.modules.system.dept.model import DeptModel
from app.modules.system.role.model import RoleModel
from app.modules.system.role.schema import RoleQueryParam
from app.modules.system.role.service import RoleService
from app.modules.system.user.schema import UserQueryParam
from app.modules.system.user.service import UserService
from app.modules.task.approval.templates import (
    build_approval_chain,
    validate_template_payload,
)


@pytest.mark.parametrize(
    ("template_code", "payload"),
    [
        ("permission_change", {"role_ids": [], "reason": "补充权限"}),
        ("permission_change", {"role_ids": [3], "reason": "   "}),
        ("permission_change", {"role_ids": [3]}),
        ("sensitive_operation", {"action_code": "force_offline", "reason": "违规"}),
        ("sensitive_operation", {"action_code": "user_export", "reason": "   "}),
        ("sensitive_operation", {"action_code": "drop_table", "reason": "测试"}),
        ("task_publish", {"target_type": "database", "target_id": 1, "reason": "上线"}),
        ("task_publish", {"target_type": "cron_node", "target_id": 1}),
        ("unknown_template", {"reason": "测试"}),
    ],
)
def test_validate_template_payload_rejects_invalid_input(template_code: str, payload: dict) -> None:
    with pytest.raises(CustomException):
        validate_template_payload(template_code, payload)


def test_validate_template_payload_normalizes_and_summarizes() -> None:
    permission = validate_template_payload(
        "permission_change", {"role_ids": [2, 2, 3], "reason": "  补充权限  "}
    )
    assert permission.payload == {"role_ids": [2, 3], "reason": "补充权限"}
    assert permission.title == "权限变更申请"
    assert permission.summary == "申请角色：2,3；原因：补充权限"

    export = validate_template_payload(
        "sensitive_operation",
        {"action_code": "user_export", "reason": " 审计 ", "keyword": "张", "dept_id": 1, "status": 0},
    )
    assert export.payload == {
        "action_code": "user_export",
        "reason": "审计",
        "keyword": "张",
        "dept_id": 1,
        "status": 0,
    }
    assert export.title == "敏感操作申请"
    assert export.summary == "导出用户；原因：审计"

    offline = validate_template_payload(
        "sensitive_operation", {"action_code": "force_offline", "reason": "违规", "user_id": 3}
    )
    assert offline.payload == {"action_code": "force_offline", "reason": "违规", "user_id": 3}
    assert offline.summary == "强制下线用户 #3；原因：违规"

    publish = validate_template_payload(
        "task_publish", {"target_type": "orchestration", "target_id": 7, "reason": "上线"}
    )
    assert publish.payload == {"target_type": "orchestration", "target_id": 7, "reason": "上线"}
    assert publish.title == "任务上线申请"
    assert publish.summary == "流程编排 #7 上线；原因：上线"


async def _load_people_and_roles() -> tuple[dict[str, int], dict[str, int]]:
    async with async_db_session() as db:
        system_auth = AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))
        users = await UserService(system_auth, db).get_list(
            UserQueryParam(status=0), order_by=[{"id": "asc"}]
        )
        roles = await RoleService(system_auth, db).get_list(RoleQueryParam(status=0))
    return {u.username: u.id for u in users if u.username}, {r.code: r.id for r in roles}


async def _build_chain_for(username: str, template_code: str, payload: dict):
    async with async_db_session() as db:
        system_auth = AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))
        users = await UserService(system_auth, db).get_list(
            UserQueryParam(status=0), order_by=[{"id": "asc"}]
        )
        user = next(u for u in users if u.username == username)
        auth = AuthSchema(
            user=CoreUserSchema(
                id=user.id,
                username=user.username,
                name=user.name,
                dept_id=user.dept_id,
                is_superuser=user.is_superuser,
            )
        )
        return await build_approval_chain(auth, db, template_code, payload)


async def _set_dept_leader(leader_id: int | None) -> None:
    async with async_db_session() as db:
        async with db.begin():
            await db.execute(update(DeptModel).where(DeptModel.id == 1).values(leader_id=leader_id))


async def _read_dept_leader() -> int | None:
    async with async_db_session() as db:
        return (await db.get(DeptModel, 1)).leader_id


async def _check_missing_leader_and_self_leader() -> None:
    original = await _read_dept_leader()
    ids, roles = await _load_people_and_roles()
    payload = {"role_ids": [roles["USER"]], "reason": "测试"}
    try:
        await _set_dept_leader(None)
        chain = await _build_chain_for("user", "permission_change", payload)
        assert [s.title for s in chain] == ["管理员"]
        assert set(chain[0].candidate_ids) == {ids["super"], ids["admin"]}

        await _set_dept_leader(ids["user"])
        chain = await _build_chain_for("user", "permission_change", payload)
        assert [s.title for s in chain] == ["管理员"]
        assert ids["user"] not in chain[0].candidate_ids

        await _set_dept_leader(ids["admin"])
        chain = await _build_chain_for("user", "permission_change", payload)
        assert [s.title for s in chain] == ["部门负责人", "管理员"]
        assert chain[0].candidate_ids == [ids["admin"]]
    finally:
        await _set_dept_leader(original)


def test_build_approval_chain_skips_empty_or_self_leader_and_resolves_admins(test_client: TestClient) -> None:
    portal = test_client.portal
    assert portal is not None
    portal.call(_check_missing_leader_and_self_leader)


async def _check_admin_chain_rules() -> None:
    original = await _read_dept_leader()
    ids, roles = await _load_people_and_roles()
    base_payload = {"role_ids": [roles["USER"]], "reason": "测试"}
    try:
        await _set_dept_leader(None)

        # 申请人自己是管理员时，候选管理员必须排除申请人自己。
        chain = await _build_chain_for("admin", "permission_change", base_payload)
        assert [s.title for s in chain] == ["管理员"]
        assert chain[0].candidate_ids == [ids["super"]]

        # 申请 ADMIN 角色时，管理员步之后额外追加 SUPER_ADMIN 审批步。
        chain = await _build_chain_for(
            "user", "permission_change", {"role_ids": [roles["ADMIN"]], "reason": "测试"}
        )
        assert [s.title for s in chain] == ["管理员", "超级管理员"]
        assert chain[-1].candidate_ids == [ids["super"]]

        # 禁止申请超级管理员角色。
        with pytest.raises(CustomException):
            await _build_chain_for(
                "user", "permission_change", {"role_ids": [roles["SUPER_ADMIN"]], "reason": "测试"}
            )
    finally:
        await _set_dept_leader(original)


def test_build_approval_chain_excludes_applicant_and_adds_super_step(test_client: TestClient) -> None:
    portal = test_client.portal
    assert portal is not None
    portal.call(_check_admin_chain_rules)


async def _check_no_candidates_fails() -> None:
    original = await _read_dept_leader()
    _, roles = await _load_people_and_roles()
    payload = {"role_ids": [roles["USER"]], "reason": "测试"}
    try:
        await _set_dept_leader(None)
        async with async_db_session() as db:
            async with db.begin():
                await db.execute(
                    update(RoleModel).where(RoleModel.code.in_(["ADMIN", "SUPER_ADMIN"])).values(status=1)
                )
        with pytest.raises(CustomException):
            await _build_chain_for("user", "permission_change", payload)
    finally:
        await _set_dept_leader(original)
        async with async_db_session() as db:
            async with db.begin():
                await db.execute(
                    update(RoleModel).where(RoleModel.code.in_(["ADMIN", "SUPER_ADMIN"])).values(status=0)
                )


def test_build_approval_chain_rejects_when_no_candidate(test_client: TestClient) -> None:
    portal = test_client.portal
    assert portal is not None
    portal.call(_check_no_candidates_fails)
