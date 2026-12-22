"""审批模板注册表：校验申请内容并解析审批链。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.exceptions import CustomException
from app.modules.system.dept.service import DeptService
from app.modules.system.role.schema import RoleQueryParam
from app.modules.system.role.service import RoleService
from app.modules.system.user.schema import UserQueryParam
from app.modules.system.user.service import UserService

from .schema import PermissionChangePayload, SensitiveOperationPayload, TaskPublishPayload

PERMISSION_CHANGE = "permission_change"
SENSITIVE_OPERATION = "sensitive_operation"
TASK_PUBLISH = "task_publish"

_TEMPLATE_MODELS: dict[str, type[BaseModel]] = {
    PERMISSION_CHANGE: PermissionChangePayload,
    SENSITIVE_OPERATION: SensitiveOperationPayload,
    TASK_PUBLISH: TaskPublishPayload,
}

_ACTION_LABELS = {"user_export": "导出用户", "force_offline": "强制下线"}
_TARGET_LABELS = {"orchestration": "流程编排", "cron_node": "定时节点"}


@dataclass(frozen=True)
class ValidatedPayload:
    """通过模板校验并规范化的申请内容。"""

    template_code: str
    payload: dict[str, Any]
    title: str
    summary: str


@dataclass(frozen=True)
class StepDraft:
    """一个待落库的审批步骤草案。"""

    title: str
    candidate_ids: list[int]


def _validation_message(exc: ValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "申请内容格式不正确"
    first = errors[0]
    field = ".".join(str(part) for part in first.get("loc", ())) or "payload"
    return f"申请内容不正确：{field} {first.get('msg', '格式错误')}"


def _system_auth() -> AuthSchema:
    """候选审批人解析不应受申请人数据范围影响。"""
    return AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))


def validate_template_payload(template_code: str, payload: dict) -> ValidatedPayload:
    """校验三类模板字段，返回规范化 payload、标题和摘要。"""
    model_cls = _TEMPLATE_MODELS.get(template_code)
    if model_cls is None:
        raise CustomException(msg=f"未知的审批模板：{template_code}")

    try:
        parsed = model_cls.model_validate(payload)
    except ValidationError as exc:
        raise CustomException(msg=_validation_message(exc)) from exc

    if template_code == PERMISSION_CHANGE:
        data = parsed.model_dump()
        reason = data["reason"]
        title = "权限变更申请"
        summary = f"申请角色：{','.join(str(i) for i in data['role_ids'])}；原因：{reason}"
    elif template_code == SENSITIVE_OPERATION:
        data = parsed.model_dump(exclude_none=True)
        reason = data["reason"]
        title = "敏感操作申请"
        if data["action_code"] == "user_export":
            summary = f"{_ACTION_LABELS['user_export']}；原因：{reason}"
        else:
            summary = f"{_ACTION_LABELS['force_offline']}用户 #{data['user_id']}；原因：{reason}"
    else:
        data = parsed.model_dump()
        reason = data["reason"]
        title = "任务上线申请"
        summary = f"{_TARGET_LABELS[data['target_type']]} #{data['target_id']} 上线；原因：{reason}"

    return ValidatedPayload(template_code=template_code, payload=data, title=title, summary=summary)


async def _active_roles(db: AsyncSession):
    system_auth = _system_auth()
    return await RoleService(system_auth, db).get_list(RoleQueryParam(status=0))


async def _active_users(db: AsyncSession):
    system_auth = _system_auth()
    return await UserService(system_auth, db).get_list(UserQueryParam(status=0), order_by=[{"id": "asc"}])


def _admin_role_ids(roles) -> set[int]:
    return {role.id for role in roles if role.code in {"ADMIN", "SUPER_ADMIN"}}


def _users_with_any_role(users, role_ids: set[int], *, applicant_id: int) -> list[int]:
    candidates = [user.id for user in users if user.id != applicant_id and set(user.role_ids or []) & role_ids]
    return list(dict.fromkeys(candidates))


async def build_approval_chain(
    auth: AuthSchema, db: AsyncSession, template_code: str, payload: dict
) -> list[StepDraft]:
    """按固定规则解析审批链；空候选步骤跳过，整条链为空时拒绝提交。"""
    validated = validate_template_payload(template_code, payload)
    data = validated.payload
    applicant_id = auth.user.id
    applicant_dept_id = auth.user.dept_id

    roles = await _active_roles(db)
    role_by_id = {role.id: role for role in roles}

    request_admin = False
    if template_code == PERMISSION_CHANGE:
        requested = [role_by_id.get(role_id) for role_id in data["role_ids"]]
        if any(role is None for role in requested):
            raise CustomException(msg="所选角色不存在或已停用")
        if any(role.code == "SUPER_ADMIN" for role in requested if role is not None):
            raise CustomException(msg="不能申请超级管理员角色")
        request_admin = any(role.code == "ADMIN" for role in requested if role is not None)

    users = await _active_users(db)
    active_user_ids = {user.id for user in users}
    steps: list[StepDraft] = []

    if applicant_dept_id is not None:
        dept = await DeptService(_system_auth(), db).detail(applicant_dept_id)
        leader_id = dept.leader_id
        if leader_id and leader_id != applicant_id and leader_id in active_user_ids:
            steps.append(StepDraft(title="部门负责人", candidate_ids=[leader_id]))

    admin_ids = _users_with_any_role(users, _admin_role_ids(roles), applicant_id=applicant_id)
    if admin_ids:
        steps.append(StepDraft(title="管理员", candidate_ids=admin_ids))

    if template_code == PERMISSION_CHANGE and request_admin:
        super_ids = {role.id for role in roles if role.code == "SUPER_ADMIN"}
        super_candidates = _users_with_any_role(users, super_ids, applicant_id=applicant_id)
        if super_candidates:
            steps.append(StepDraft(title="超级管理员", candidate_ids=super_candidates))

    if not steps:
        raise CustomException(msg="没有可用的审批人，请先配置部门负责人或管理员角色")
    return steps
