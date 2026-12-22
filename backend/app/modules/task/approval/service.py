from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import RET
from app.core.base_schema import AuthSchema, CoreUserSchema, PageResultSchema
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.modules.system.message.service import MessageService
from app.modules.system.role.service import RoleService
from app.modules.system.user.service import UserService
from app.modules.task.cronjob.node.service import NodeService
from app.modules.task.orchestration.service import OrchestrationService

from .effect import (
    ApprovalInvalidError,
    capture_publish_snapshot,
    execute_approval,
    export_file_path,
    export_is_expired,
)
from .model import ApprovalEventModel, ApprovalRequestModel, ApprovalStepModel
from .schema import (
    ApprovalCountSchema,
    ApprovalOptionSchema,
    ApprovalOptionsOutSchema,
    ApprovalOutSchema,
    ApprovalStepOutSchema,
    ApprovalTemplateSchema,
)
from .templates import (
    PERMISSION_CHANGE,
    SENSITIVE_OPERATION,
    TASK_PUBLISH,
    build_approval_chain,
    validate_template_payload,
)

_TEMPLATE_OPTIONS = (
    (PERMISSION_CHANGE, "权限变更", "给自己申请新增角色，经审批后授予。"),
    (SENSITIVE_OPERATION, "敏感操作", "申请导出用户数据或强制目标用户下线。"),
    (TASK_PUBLISH, "任务上线", "申请启用已停用的流程编排或定时任务节点。"),
)
_MANAGE_PERMISSION = "module_task:approval:manage"


class ApprovalService:
    """审批中心：申请提交、查询与审批状态迁移。"""

    def __init__(self, auth: AuthSchema, db: AsyncSession, redis: Any | None = None) -> None:
        self.auth = auth
        self.db = db
        self.redis = redis
        self.uid = int(auth.user.id) if auth.user and auth.user.id else 0

    @staticmethod
    def templates() -> list[ApprovalTemplateSchema]:
        return [
            ApprovalTemplateSchema(code=code, title=title, description=description)
            for code, title, description in _TEMPLATE_OPTIONS
        ]

    async def options(self) -> ApprovalOptionsOutSchema:
        """申请人只读选项：角色、用户、停用的流程编排和定时节点。"""
        system_auth = AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))
        roles = await RoleService(system_auth, self.db).get_list()
        users = await UserService(system_auth, self.db).get_list()
        orchestration_page = await OrchestrationService(system_auth, self.db).page(1, 200)
        node_page = await NodeService(system_auth, self.db).page(1, 200)

        def plain(item: Any) -> dict[str, Any]:
            return item.model_dump() if hasattr(item, "model_dump") else dict(item)

        role_items = [
            ApprovalOptionSchema(id=int(item.id), name=item.name, code=item.code)
            for item in roles
            if getattr(item, "status", 0) == 0
        ]
        user_items = [
            ApprovalOptionSchema(
                id=int(getattr(item, "id", 0)),
                name=getattr(item, "name", None) or getattr(item, "username", "") or str(getattr(item, "id", "")),
                code=getattr(item, "username", None),
            )
            for item in users
            if getattr(item, "status", 0) == 0
        ]
        orchestration_items = [
            ApprovalOptionSchema(id=int(d["id"]), name=str(d.get("name") or f"流程编排 #{d['id']}"))
            for d in (plain(item) for item in orchestration_page.items)
            if d.get("status") == 1
        ]
        node_items = [
            ApprovalOptionSchema(id=int(d["id"]), name=str(d.get("name") or f"定时节点 #{d['id']}"))
            for d in (plain(item) for item in node_page.items)
            if d.get("status") == 1
        ]
        return ApprovalOptionsOutSchema(
            roles=role_items,
            users=user_items,
            orchestrations=orchestration_items,
            nodes=node_items,
        )

    def _display_name(self) -> str:
        return self.auth.user.name or self.auth.user.username or f"用户{self.uid}"

    def _has_manage_permission(self) -> bool:
        return bool(self.auth.user.is_superuser) or _MANAGE_PERMISSION in set(self.auth.permissions or [])

    def _require_manage(self) -> None:
        if not self._has_manage_permission():
            raise CustomException(msg="无权限管理审批申请", code=RET.FORBIDDEN.code)

    @staticmethod
    def _now() -> datetime:
        return datetime.now(UTC)

    async def _get_request(self, request_id: int, *, lock: bool = False) -> ApprovalRequestModel:
        stmt = select(ApprovalRequestModel).where(
            ApprovalRequestModel.id == request_id,
            ApprovalRequestModel.is_deleted.is_(False),
        )
        if lock:
            stmt = stmt.with_for_update()
        request = await self.db.scalar(stmt)
        if request is None:
            raise CustomException(msg="审批申请不存在", code=RET.NOT_FOUND.code)
        return request

    async def _get_steps(self, request_id: int) -> list[ApprovalStepModel]:
        rows = await self.db.scalars(
            select(ApprovalStepModel)
            .where(ApprovalStepModel.request_id == request_id, ApprovalStepModel.is_deleted.is_(False))
            .order_by(ApprovalStepModel.step_no)
        )
        return list(rows.all())

    async def _get_events(self, request_id: int) -> list[ApprovalEventModel]:
        rows = await self.db.scalars(
            select(ApprovalEventModel)
            .where(ApprovalEventModel.request_id == request_id, ApprovalEventModel.is_deleted.is_(False))
            .order_by(ApprovalEventModel.created_time, ApprovalEventModel.id)
        )
        return list(rows.all())

    async def _build_outs(self, requests: list[ApprovalRequestModel]) -> list[ApprovalOutSchema]:
        if not requests:
            return []
        ids = [item.id for item in requests]

        steps = list(
            (
                await self.db.scalars(
                    select(ApprovalStepModel)
                    .where(ApprovalStepModel.request_id.in_(ids), ApprovalStepModel.is_deleted.is_(False))
                    .order_by(ApprovalStepModel.request_id, ApprovalStepModel.step_no)
                )
            ).all()
        )
        events = list(
            (
                await self.db.scalars(
                    select(ApprovalEventModel)
                    .where(ApprovalEventModel.request_id.in_(ids), ApprovalEventModel.is_deleted.is_(False))
                    .order_by(ApprovalEventModel.created_time, ApprovalEventModel.id)
                )
            ).all()
        )

        step_map: dict[int, list[ApprovalStepOutSchema]] = {}
        for step in steps:
            step_map.setdefault(step.request_id, []).append(ApprovalStepOutSchema.model_validate(step))
        event_map: dict[int, list[ApprovalEventModel]] = {}
        for event in events:
            event_map.setdefault(event.request_id, []).append(event)

        result: list[ApprovalOutSchema] = []
        for request in requests:
            out = ApprovalOutSchema.model_validate(request)
            out.steps = step_map.get(request.id, [])
            out.events = [
                {
                    "id": event.id,
                    "uuid": event.uuid,
                    "created_time": event.created_time,
                    "updated_time": event.updated_time,
                    "is_deleted": event.is_deleted,
                    "deleted_time": event.deleted_time,
                    "request_id": event.request_id,
                    "event": event.event,
                    "operator_id": event.operator_id,
                    "operator_name": event.operator_name,
                    "comment": event.comment,
                }
                for event in event_map.get(request.id, [])
            ]
            result.append(out)
        return result

    async def _to_out(self, request: ApprovalRequestModel) -> ApprovalOutSchema:
        return (await self._build_outs([request]))[0]

    @staticmethod
    def _page(items: list[ApprovalOutSchema], total: int, page_no: int, page_size: int):
        return PageResultSchema(
            page_no=page_no,
            page_size=page_size,
            total=total,
            has_next=page_no * page_size < total,
            items=items,
        )

    async def list_my(self, page_no: int, page_size: int) -> PageResultSchema[ApprovalOutSchema]:
        where = (ApprovalRequestModel.is_deleted.is_(False), ApprovalRequestModel.applicant_id == self.uid)
        total = int(await self.db.scalar(select(func.count()).select_from(ApprovalRequestModel).where(*where)) or 0)
        rows = list(
            (
                await self.db.scalars(
                    select(ApprovalRequestModel)
                    .where(*where)
                    .order_by(ApprovalRequestModel.created_time.desc(), ApprovalRequestModel.id.desc())
                    .offset((page_no - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
        )
        return self._page(await self._build_outs(rows), total, page_no, page_size)

    async def _pending_requests(self) -> list[ApprovalRequestModel]:
        requests = list(
            (
                await self.db.scalars(
                    select(ApprovalRequestModel)
                    .where(
                        ApprovalRequestModel.is_deleted.is_(False),
                        ApprovalRequestModel.status == "pending",
                    )
                    .order_by(ApprovalRequestModel.created_time.desc(), ApprovalRequestModel.id.desc())
                )
            ).all()
        )
        if not requests:
            return []
        ids = [item.id for item in requests]
        steps = list(
            (
                await self.db.scalars(
                    select(ApprovalStepModel).where(
                        ApprovalStepModel.request_id.in_(ids),
                        ApprovalStepModel.is_deleted.is_(False),
                        ApprovalStepModel.status == "pending",
                    )
                )
            ).all()
        )
        pending_steps = {(step.request_id, step.step_no): step for step in steps}
        matched: list[ApprovalRequestModel] = []
        for request in requests:
            step = pending_steps.get((request.id, request.current_step))
            if step and self.uid in (step.candidate_ids or []):
                matched.append(request)
        return matched

    async def list_pending(self, page_no: int, page_size: int) -> PageResultSchema[ApprovalOutSchema]:
        matched = await self._pending_requests()
        items = matched[(page_no - 1) * page_size : page_no * page_size]
        return self._page(await self._build_outs(items), len(matched), page_no, page_size)

    async def pending_count(self) -> ApprovalCountSchema:
        return ApprovalCountSchema(pending=len(await self._pending_requests()))

    async def list_handled(self, page_no: int, page_size: int) -> PageResultSchema[ApprovalOutSchema]:
        ids = list(
            (
                await self.db.scalars(
                    select(ApprovalStepModel.request_id)
                    .where(
                        ApprovalStepModel.handler_id == self.uid,
                        ApprovalStepModel.status.in_(("approved", "rejected")),
                        ApprovalStepModel.is_deleted.is_(False),
                    )
                    .distinct()
                )
            ).all()
        )
        total = len(ids)
        if not ids:
            return self._page([], 0, page_no, page_size)
        rows = list(
            (
                await self.db.scalars(
                    select(ApprovalRequestModel)
                    .where(ApprovalRequestModel.id.in_(ids), ApprovalRequestModel.is_deleted.is_(False))
                    .order_by(ApprovalRequestModel.created_time.desc(), ApprovalRequestModel.id.desc())
                    .offset((page_no - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
        )
        return self._page(await self._build_outs(rows), total, page_no, page_size)

    async def list_all(self, page_no: int, page_size: int) -> PageResultSchema[ApprovalOutSchema]:
        self._require_manage()
        where = (ApprovalRequestModel.is_deleted.is_(False),)
        total = int(await self.db.scalar(select(func.count()).select_from(ApprovalRequestModel).where(*where)) or 0)
        rows = list(
            (
                await self.db.scalars(
                    select(ApprovalRequestModel)
                    .where(*where)
                    .order_by(ApprovalRequestModel.created_time.desc(), ApprovalRequestModel.id.desc())
                    .offset((page_no - 1) * page_size)
                    .limit(page_size)
                )
            ).all()
        )
        return self._page(await self._build_outs(rows), total, page_no, page_size)

    async def detail(self, request_id: int) -> ApprovalOutSchema:
        request = await self._get_request(request_id)
        steps = await self._get_steps(request_id)
        candidates = {int(uid) for step in steps for uid in (step.candidate_ids or [])}
        if self.uid != request.applicant_id and self.uid not in candidates and not self._has_manage_permission():
            raise CustomException(msg="无权查看该审批申请", code=RET.FORBIDDEN.code)
        return await self._to_out(request)

    async def _add_event(
        self,
        request_id: int,
        event: str,
        *,
        comment: str | None = None,
        operator_id: int | None = None,
        operator_name: str | None = None,
    ) -> None:
        self.db.add(
            ApprovalEventModel(
                request_id=request_id,
                event=event,
                operator_id=operator_id,
                operator_name=operator_name,
                comment=comment,
            )
        )

    async def _notify(
        self,
        request: ApprovalRequestModel,
        user_ids: list[int],
        *,
        title: str,
        content: str,
        key: str,
    ) -> None:
        await MessageService.create_messages(
            self.db,
            user_ids,
            title=title,
            content=content,
            message_type="system",
            biz_type="task_approval",
            biz_id=str(request.id),
            link="/task/approval",
            dedupe_key=f"task_approval:{request.id}:{key}",
        )

    async def submit(self, template_code: str, payload: dict[str, Any]) -> ApprovalOutSchema:
        validated = validate_template_payload(template_code, payload)
        chain = await build_approval_chain(self.auth, self.db, template_code, validated.payload)
        request_payload = dict(validated.payload)
        if template_code == TASK_PUBLISH:
            request_payload["_snapshot"] = await capture_publish_snapshot(self.auth, self.db, validated.payload)
        request = ApprovalRequestModel(
            template_code=template_code,
            title=validated.title,
            applicant_id=self.uid,
            applicant_name=self._display_name(),
            dept_id=self.auth.user.dept_id,
            payload=request_payload,
            summary=validated.summary,
            status="pending",
            current_step=1,
            total_steps=len(chain),
            result=None,
            finished_time=None,
        )
        self.db.add(request)
        await self.db.flush()

        for index, step_draft in enumerate(chain, start=1):
            self.db.add(
                ApprovalStepModel(
                    request_id=request.id,
                    step_no=index,
                    title=step_draft.title,
                    candidate_ids=step_draft.candidate_ids,
                    status="pending",
                )
            )
        await self._add_event(
            request.id,
            "submitted",
            operator_id=self.uid,
            operator_name=self._display_name(),
            comment=validated.summary,
        )
        await self.db.flush()

        first_candidates = chain[0].candidate_ids
        await self._notify(
            request,
            first_candidates,
            title=f"待审批：{request.title}",
            content=f"{request.applicant_name} 提交了「{request.title}」，请及时处理。",
            key=f"step:{1}:pending",
        )
        await self.db.flush()
        return await self._to_out(request)

    async def _get_current_step(self, request: ApprovalRequestModel) -> ApprovalStepModel:
        step = await self.db.scalar(
            select(ApprovalStepModel).where(
                ApprovalStepModel.request_id == request.id,
                ApprovalStepModel.step_no == request.current_step,
                ApprovalStepModel.is_deleted.is_(False),
            )
        )
        if step is None or step.status != "pending":
            raise CustomException(msg="审批步骤不存在或已处理", code=RET.CONFLICT.code)
        return step

    def _require_candidate(self, request: ApprovalRequestModel, step: ApprovalStepModel) -> None:
        if self.uid == request.applicant_id:
            raise CustomException(msg="申请人不能审批自己的申请", code=RET.FORBIDDEN.code)
        if self.uid not in (step.candidate_ids or []):
            raise CustomException(msg="无权处理当前审批步骤", code=RET.FORBIDDEN.code)

    @staticmethod
    def _ensure_pending(request: ApprovalRequestModel) -> None:
        if request.status != "pending":
            raise CustomException(msg="该审批申请已处理，请刷新后重试", code=RET.CONFLICT.code)

    async def approve(self, request_id: int, comment: str = "") -> ApprovalOutSchema:
        request = await self._get_request(request_id, lock=True)
        self._ensure_pending(request)
        step = await self._get_current_step(request)
        self._require_candidate(request, step)
        now = self._now()
        cleaned = (comment or "").strip() or None
        step.status = "approved"
        step.handler_id = self.uid
        step.handler_name = self._display_name()
        step.comment = cleaned
        step.handled_time = now
        await self._add_event(
            request.id,
            "approved",
            comment=cleaned,
            operator_id=self.uid,
            operator_name=self._display_name(),
        )

        if request.current_step < request.total_steps:
            request.current_step += 1
            await self.db.flush()
            next_step = await self._get_current_step(request)
            await self._notify(
                request,
                next_step.candidate_ids or [],
                title=f"待审批：{request.title}",
                content=f"{request.applicant_name} 的「{request.title}」进入下一步审批，请及时处理。",
                key=f"step:{request.current_step}:pending",
            )
            await self.db.flush()
            return await self._to_out(request)

        # 最终通过先进入 executing；真实执行成功后再置 approved。
        request.status = "executing"
        await self.db.flush()
        await self.db.commit()
        return await self._execute_after_commit(request)

    async def _execute_after_commit(self, request: ApprovalRequestModel) -> ApprovalOutSchema:
        """在独立事务边界之外执行幂等业务动作，并记录最终结果。"""
        try:
            result = await execute_approval(self.auth, request, self.db, redis=self.redis)
        except ApprovalInvalidError as exc:
            reason = str(exc)
            request.status = "invalid"
            request.result = {"error": reason}
            request.finished_time = self._now()
            await self._add_event(request.id, "invalid", comment=reason)
            await self.db.flush()
            await self._notify(
                request,
                [request.applicant_id],
                title=f"审批已失效：{request.title}",
                content=f"「{request.title}」审批通过前复检未通过：{reason}",
                key="invalid",
            )
            await self.db.commit()
        except Exception as exc:  # noqa: BLE001 - 执行失败要落库，允许管理员重试
            logger.exception("审批申请 {} 执行失败", request.id)
            request.status = "execution_failed"
            request.result = {"error": str(exc)}
            await self._add_event(request.id, "execution_failed", comment=str(exc)[:500])
            await self.db.commit()
        else:
            request.status = "approved"
            request.result = result
            request.finished_time = self._now()
            await self._add_event(request.id, "executed", comment="审批通过并已执行")
            await self.db.flush()
            await self._notify(
                request,
                [request.applicant_id],
                title=f"审批已通过：{request.title}",
                content=f"「{request.title}」已审批通过并执行完成。",
                key="approved",
            )
            await self.db.commit()
        return await self._to_out(request)

    async def retry(self, request_id: int) -> ApprovalOutSchema:
        """管理员重试失败或超过 60 秒仍停在 executing 的申请。"""
        self._require_manage()
        request = await self._get_request(request_id, lock=True)
        if request.status == "execution_failed":
            pass
        elif request.status == "executing":
            updated = request.updated_time
            if updated is not None and updated.tzinfo is None:
                updated = updated.replace(tzinfo=UTC)
            if updated is not None and (self._now() - updated).total_seconds() < 60:
                raise CustomException(msg="审批正在执行中，请稍后再试", code=RET.CONFLICT.code)
        else:
            raise CustomException(msg="只有执行失败或超时的申请才能重试", code=RET.CONFLICT.code)

        request.status = "executing"
        request.updated_time = self._now()
        request.result = None
        await self._add_event(
            request.id,
            "retried",
            operator_id=self.uid,
            operator_name=self._display_name(),
        )
        await self.db.flush()
        await self.db.commit()
        return await self._execute_after_commit(request)

    async def download_export(self, request_id: int) -> Path:
        """返回当前用户可下载的已通过用户导出文件路径。"""
        request = await self._get_request(request_id)
        if request.template_code != SENSITIVE_OPERATION or request.payload.get("action_code") != "user_export":
            raise CustomException(msg="该申请没有导出文件", code=RET.NOT_FOUND.code)
        if self.uid != request.applicant_id and not self._has_manage_permission():
            raise CustomException(msg="无权下载该导出文件", code=RET.FORBIDDEN.code)
        if request.status != "approved":
            raise CustomException(msg="审批尚未通过，无法下载", code=RET.CONFLICT.code)
        if export_is_expired(request.finished_time):
            raise CustomException(msg="导出文件已过期，请重新申请", code=410)
        path = export_file_path(request_id)
        if not path.is_file():
            raise CustomException(msg="导出文件不存在", code=RET.NOT_FOUND.code)
        return path

    async def reject(self, request_id: int, comment: str) -> ApprovalOutSchema:
        cleaned = (comment or "").strip()
        if not cleaned:
            raise CustomException(msg="请填写驳回意见", code=RET.BAD_REQUEST.code)
        request = await self._get_request(request_id, lock=True)
        self._ensure_pending(request)
        step = await self._get_current_step(request)
        self._require_candidate(request, step)
        now = self._now()
        step.status = "rejected"
        step.handler_id = self.uid
        step.handler_name = self._display_name()
        step.comment = cleaned
        step.handled_time = now
        request.status = "rejected"
        request.finished_time = now
        await self._add_event(
            request.id,
            "rejected",
            comment=cleaned,
            operator_id=self.uid,
            operator_name=self._display_name(),
        )
        await self.db.flush()
        await self._notify(
            request,
            [request.applicant_id],
            title=f"审批被驳回：{request.title}",
            content=f"「{request.title}」被驳回，意见：{cleaned}",
            key="rejected",
        )
        await self.db.flush()
        return await self._to_out(request)

    async def cancel(self, request_id: int) -> ApprovalOutSchema:
        request = await self._get_request(request_id, lock=True)
        if request.applicant_id != self.uid:
            raise CustomException(msg="只有申请人可以撤回申请", code=RET.FORBIDDEN.code)
        self._ensure_pending(request)
        step = await self._get_current_step(request)
        request.status = "cancelled"
        request.finished_time = self._now()
        await self._add_event(
            request.id,
            "cancelled",
            operator_id=self.uid,
            operator_name=self._display_name(),
        )
        await self.db.flush()
        await self._notify(
            request,
            step.candidate_ids or [],
            title=f"申请已撤回：{request.title}",
            content=f"{request.applicant_name} 已撤回「{request.title}」，无需继续审批。",
            key=f"step:{request.current_step}:cancelled",
        )
        await self.db.flush()
        return await self._to_out(request)
