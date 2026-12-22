"""审批通过后的真实业务动作。"""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.path_conf import BASE_DIR
from app.core.base_schema import AuthSchema, CoreUserSchema
from app.core.exceptions import CustomException
from app.core.permission_cache import clear_permission_cache
from app.modules.monitor.online.service import OnlineService
from app.modules.system.role.service import RoleService
from app.modules.system.user.schema import UserQueryParam
from app.modules.system.user.service import UserService
from app.modules.task.cronjob.node.service import NodeService
from app.modules.task.orchestration.schema import OrchestrationUpdateSchema
from app.modules.task.orchestration.service import OrchestrationService

from .model import ApprovalRequestModel
from .templates import PERMISSION_CHANGE, SENSITIVE_OPERATION, TASK_PUBLISH

EXPORT_DIR = BASE_DIR / "data" / "approval_exports"


class ApprovalInvalidError(Exception):
    """最终复检发现申请已不满足执行条件。"""


class ApprovalExecutionError(Exception):
    """业务动作执行失败，可以重试。"""


def export_file_path(request_id: int) -> Path:
    """审批导出文件只能由服务端按申请 ID 拼出，不能接受用户传入路径。"""
    return EXPORT_DIR / f"{request_id}.xlsx"


async def capture_publish_snapshot(auth: AuthSchema, db: AsyncSession, payload: dict[str, Any]) -> dict[str, Any]:
    """提交时保存上线目标快照，最终通过前用于发现目标已被改动。"""
    target_type = payload.get("target_type")
    target_id = int(payload.get("target_id") or 0)
    if target_type == "orchestration":
        detail = await OrchestrationService(auth, db).detail(target_id)
        if detail.status != 1:
            raise CustomException(msg="只能申请启用当前停用的流程编排")
        return {"target_type": target_type, "target_id": target_id, "rev": detail.rev}
    if target_type == "cron_node":
        detail = await NodeService(auth, db).detail(target_id)
        if detail.status != 1:
            raise CustomException(msg="只能申请启用当前停用的定时节点")
        return {
            "target_type": target_type,
            "target_id": target_id,
            "updated_time": detail.updated_time.isoformat() if detail.updated_time else None,
        }
    raise CustomException(msg="非法上线目标类型")


async def _execute_permission_change(
    app_auth: AuthSchema, request: ApprovalRequestModel, db: AsyncSession
) -> dict[str, Any]:
    role_ids = [int(role_id) for role_id in request.payload.get("role_ids", [])]
    if not role_ids:
        raise ApprovalInvalidError("申请角色不能为空")

    roles_by_id = {
        role["id"]: role for role in await RoleService(app_auth, db).get_roles_for_approval(role_ids)
    }
    roles = []
    for role_id in role_ids:
        role = roles_by_id.get(role_id)
        if role is None:
            raise ApprovalInvalidError(f"申请角色 #{role_id} 已不存在")
        if role["is_deleted"] or role["status"] != 0:
            raise ApprovalInvalidError(f"申请角色「{role['name']}」已停用")
        if role["code"] == "SUPER_ADMIN":
            raise ApprovalInvalidError("不能申请超级管理员角色")
        roles.append(role)

    # 审批已经批准了这次“追加角色”，写入角色关联需要系统身份；
    # 申请人自己的数据范围只影响可见数据，不能用来写 sys_user_roles。
    system_auth = AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))
    user_service = UserService(system_auth, db)
    current = await user_service.detail(request.applicant_id)
    existing = set(current.role_ids or [])
    additions = [role["id"] for role in roles if role["id"] not in existing]
    if not additions:
        raise ApprovalInvalidError("申请人已拥有所申请的全部角色")

    await user_service._set_user_roles([request.applicant_id], sorted(existing | set(additions)))
    await clear_permission_cache(user_id=request.applicant_id)
    await db.flush()
    return {"roles_added": additions, "role_ids": sorted(existing | set(additions))}


async def _execute_force_offline(
    app_auth: AuthSchema, request: ApprovalRequestModel, db: AsyncSession, redis: Any
) -> dict[str, Any]:
    target_id = int(request.payload.get("user_id") or 0)
    if target_id == request.applicant_id:
        raise ApprovalInvalidError("不能强制自己下线")
    try:
        target = await UserService(app_auth, db).detail(target_id)
    except CustomException as exc:
        raise ApprovalInvalidError("目标用户不存在或无权查看") from exc
    if target.is_superuser:
        raise ApprovalInvalidError("不能强制超级管理员下线")
    if redis is None:
        raise ApprovalExecutionError("Redis 未就绪，无法执行强制下线")
    sessions = await OnlineService.get_current_user_sessions(redis, target_id, db)
    session_ids = [item["session_id"] for item in sessions if item.get("session_id")]
    for session_id in session_ids:
        await OnlineService.delete_online(redis, session_id)
    return {"user_id": target_id, "terminated_sessions": len(session_ids)}


async def _execute_user_export(
    app_auth: AuthSchema, request: ApprovalRequestModel, db: AsyncSession
) -> dict[str, Any]:
    keyword = (request.payload.get("keyword") or "").strip()
    dept_id = request.payload.get("dept_id")
    status = request.payload.get("status")
    user_service = UserService(app_auth, db)

    if keyword:
        by_username = await user_service.get_list(UserQueryParam(username=keyword, dept_id=dept_id, status=status))
        by_name = await user_service.get_list(UserQueryParam(name=keyword, dept_id=dept_id, status=status))
        user_list = list({item.id: item for item in [*by_username, *by_name]}.values())
    else:
        user_list = await user_service.get_list(UserQueryParam(dept_id=dept_id, status=status))
    if not user_list:
        raise ApprovalInvalidError("按当前条件没有可导出的用户")
    data = await UserService.export_list([item.model_dump() for item in user_list])

    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = export_file_path(request.id)
    await asyncio.to_thread(path.write_bytes, data)
    return {"file_name": f"用户导出_{request.id}.xlsx", "row_count": len(user_list)}


async def _execute_task_publish(
    app_auth: AuthSchema, request: ApprovalRequestModel, db: AsyncSession
) -> dict[str, Any]:
    snapshot = request.payload.get("_snapshot") or {}
    target_type = request.payload.get("target_type")
    target_id = int(request.payload.get("target_id") or 0)
    if not snapshot or snapshot.get("target_id") != target_id or snapshot.get("target_type") != target_type:
        raise ApprovalInvalidError("上线目标快照缺失，请重新发起申请")

    if target_type == "orchestration":
        service = OrchestrationService(app_auth, db)
        try:
            detail = await service.detail(target_id)
        except CustomException as exc:
            raise ApprovalInvalidError("上线目标已不存在或无权访问") from exc
        if detail.status != 1:
            raise ApprovalInvalidError("流程编排当前不是停用状态")
        if detail.rev != snapshot.get("rev"):
            raise ApprovalInvalidError("流程编排已被修改，请重新发起上线申请")
        await service.update(
            target_id,
            OrchestrationUpdateSchema(
                name=detail.name,
                description=detail.description,
                graph=detail.graph,
                status=0,
                rev=detail.rev,
            ),
        )
        return {"target_type": target_type, "target_id": target_id, "enabled": True}

    if target_type == "cron_node":
        try:
            detail = await NodeService(app_auth, db).detail(target_id)
        except CustomException as exc:
            raise ApprovalInvalidError("上线目标已不存在或无权访问") from exc
        if detail.status != 1:
            raise ApprovalInvalidError("定时节点当前不是停用状态")
        changed = (detail.updated_time.isoformat() if detail.updated_time else None) != snapshot.get("updated_time")
        if changed:
            raise ApprovalInvalidError("定时节点已被修改，请重新发起上线申请")
        await NodeService(app_auth, db).batch_set_status([target_id], 0)
        return {"target_type": target_type, "target_id": target_id, "enabled": True}

    raise ApprovalInvalidError("非法上线目标类型")


async def execute_approval(
    auth: AuthSchema,
    request: ApprovalRequestModel,
    db: AsyncSession,
    redis: Any = None,
) -> dict[str, Any]:
    """执行审批通过后的业务动作；前置条件失效抛 ApprovalInvalidError，动作失败抛其他异常。"""
    applicant_auth = await UserService(auth, db).authorization_snapshot(request.applicant_id)
    try:
        if request.template_code == PERMISSION_CHANGE:
            return await _execute_permission_change(applicant_auth, request, db)
        if request.template_code == SENSITIVE_OPERATION:
            action = request.payload.get("action_code")
            if action == "user_export":
                return await _execute_user_export(applicant_auth, request, db)
            if action == "force_offline":
                return await _execute_force_offline(applicant_auth, request, db, redis)
            raise ApprovalInvalidError("未知的敏感操作")
        if request.template_code == TASK_PUBLISH:
            return await _execute_task_publish(applicant_auth, request, db)
        raise ApprovalInvalidError("未知的审批模板")
    except CustomException as exc:
        msg = getattr(exc, "msg", None) or str(exc) or "审批执行前置校验失败"
        raise ApprovalInvalidError(msg) from exc


def export_is_expired(finished_time: datetime | None) -> bool:
    """导出文件只有审批通过后 24 小时内可下载。"""
    if finished_time is None:
        return True
    if finished_time.tzinfo is None:
        finished_time = finished_time.replace(tzinfo=UTC)
    return (datetime.now(UTC) - finished_time).total_seconds() > 24 * 3600
