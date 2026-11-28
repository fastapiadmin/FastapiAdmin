"""流程编排 P0 服务层：定义/版本/发布、发起、实例、待办。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import case, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import RET, CustomException
from app.modules.system.user.model import UserModel

from .definition import (
    FieldValidationError,
    FlowEdge,
    FlowNode,
    NodePolicy,
    WorkflowDefinition,
    WorkflowSettings,
    definition_checksum,
    validate_and_clean_data,
    validate_definition,
)
from .engine import (
    Actor,
    WorkflowEngineError,
    approve_task,
    cancel_instance,
    reject_task,
    retry_instance,
    start_instance,
    transfer_task,
    withdraw_instance,
)
from .model import (
    WorkflowEventModel,
    WorkflowInstanceModel,
    WorkflowModel,
    WorkflowTaskModel,
    WorkflowVersionModel,
)
from .schema import (
    DefinitionIssueSchema,
    EventOutSchema,
    FormFieldSchema,
    FormSchemaOut,
    InstanceAbnormalSchema,
    InstanceDetailSchema,
    InstanceListItemSchema,
    InstanceQueryParam,
    PublishSchema,
    TaskOutSchema,
    ValidateResultSchema,
    VersionOutSchema,
    VersionSummarySchema,
    WorkflowCreateSchema,
    WorkflowDetailSchema,
    WorkflowListItemSchema,
    WorkflowOverviewSchema,
    WorkflowQueryParam,
    WorkflowUpdateSchema,
)


def _now() -> datetime:
    return datetime.now(UTC)


def _engine_code(code: str) -> int:
    if code in {"TASK_NOT_PENDING", "INSTANCE_FINAL", "DRAFT_CONFLICT", "TASK_FORBIDDEN", "WITHDRAW_FORBIDDEN"}:
        return RET.CONFLICT.code if code != "TASK_FORBIDDEN" and code != "WITHDRAW_FORBIDDEN" else RET.NO_PERMISSION.code
    if code in {"TRANSFER_FORBIDDEN", "STARTER_FORBIDDEN"}:
        return RET.NO_PERMISSION.code
    if code in {"INSTANCE_NOT_FOUND", "TASK_NOT_FOUND", "VERSION_NOT_FOUND", "NODE_NOT_FOUND"}:
        return RET.NOT_FOUND.code
    return RET.PARAMERR.code


def _default_definition(key: str, name: str) -> WorkflowDefinition:
    return WorkflowDefinition(
        key=key,
        name=name,
        fields=[],
        nodes=[
            FlowNode(id="n_start", type="start", name="开始"),
            FlowNode(
                id="n_a1",
                type="approval",
                name="审批",
                assignee=None,
                policy=NodePolicy(),
            ),
            FlowNode(id="n_end_ok", type="end", name="审批通过", outcome="approved"),
            FlowNode(id="n_end_no", type="end", name="审批拒绝", outcome="rejected"),
        ],
        edges=[
            FlowEdge(id="e1", **{"from": "n_start"}, to="n_a1", on="always"),
            FlowEdge(id="e2", **{"from": "n_a1"}, to="n_end_ok", on="approve"),
            FlowEdge(id="e3", **{"from": "n_a1"}, to="n_end_no", on="reject"),
        ],
        settings=WorkflowSettings(),
    )


class WorkflowService:
    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    # ── 基础 ────────────────────────────────────────────────────────────
    @property
    def _uid(self) -> int:
        return int(self.auth.user.id or 0)

    @property
    def _is_superuser(self) -> bool:
        return bool(self.auth.user.is_superuser)

    def _has(self, permission: str) -> bool:
        return self._is_superuser or permission in set(self.auth.permissions or [])

    @property
    def _actor(self) -> Actor:
        return Actor(
            id=self._uid,
            name=self.auth.user.name,
            is_superuser=self._is_superuser,
            dept_id=self.auth.user.dept_id,
        )

    def _monitor(self) -> bool:
        return self._has("module_task:workflow:monitor")

    def _manage(self) -> bool:
        return self._has("module_task:workflow:manage")

    async def _get_workflow(self, id: int, *, lock: bool = False) -> WorkflowModel:
        stmt = select(WorkflowModel).where(
            WorkflowModel.id == id, WorkflowModel.is_deleted.is_(False)
        )
        if lock:
            stmt = stmt.with_for_update()
        workflow = await self.db.scalar(stmt)
        if workflow is None:
            raise CustomException(msg="流程不存在", code=RET.NOT_FOUND.code)
        return workflow

    async def _get_version(self, id: int) -> WorkflowVersionModel:
        version = await self.db.get(WorkflowVersionModel, id)
        if version is None or version.is_deleted:
            raise CustomException(msg="流程版本不存在", code=RET.NOT_FOUND.code)
        return version

    def _definition_of(self, version: WorkflowVersionModel) -> WorkflowDefinition:
        try:
            return WorkflowDefinition.model_validate(version.definition)
        except Exception as exc:
            raise CustomException(msg=f"流程定义损坏: {exc}", code=RET.UNPROCESSABLE_ENTITY.code) from exc

    def _summary(self, version: WorkflowVersionModel | None) -> VersionSummarySchema | None:
        if version is None:
            return None
        return VersionSummarySchema(
            id=version.id,
            version=version.version,
            status=version.status,
            checksum=version.checksum or "",
            change_note=version.change_note,
            published_at=version.published_at,
            rev=version.rev or 0,
            updated_time=version.updated_time,
        )

    def _full(self, version: WorkflowVersionModel) -> VersionOutSchema:
        return VersionOutSchema(
            id=version.id,
            workflow_id=version.workflow_id,
            version=version.version,
            status=version.status,
            checksum=version.checksum or "",
            change_note=version.change_note,
            published_at=version.published_at,
            rev=version.rev or 0,
            updated_time=version.updated_time,
            definition=version.definition,
            layout=version.layout,
        )

    async def _user_names(self, ids: set[int]) -> dict[int, str]:
        if not ids:
            return {}
        rows = await self.db.execute(select(UserModel.id, UserModel.name).where(UserModel.id.in_(ids)))
        return {row.id: row.name for row in rows.all()}

    async def _active_user_ids(self) -> set[int]:
        rows = await self.db.scalars(
            select(UserModel.id).where(UserModel.is_deleted.is_(False), UserModel.status == 0)
        )
        return {int(item) for item in rows.all()}

    async def _validate(self, definition: WorkflowDefinition) -> ValidateResultSchema:
        known = await self._active_user_ids()
        issues = validate_definition(definition, known_user_ids=known)
        return ValidateResultSchema(
            valid=not any(issue.level == "error" for issue in issues),
            issues=[DefinitionIssueSchema(**issue.model_dump()) for issue in issues],
        )

    async def _assert_valid(self, definition: WorkflowDefinition) -> None:
        result = await self._validate(definition)
        if not result.valid:
            raise CustomException(
                msg="流程定义校验未通过",
                code=RET.UNPROCESSABLE_ENTITY.code,
                data={"issues": [issue.model_dump() for issue in result.issues]},
            )

    async def _is_starter(self, workflow: WorkflowModel) -> bool:
        if self._is_superuser:
            return True
        scope = workflow.starter_scope or {"scope": "all"}
        kind = scope.get("scope") or "all"
        if kind == "all":
            return True
        if kind == "users":
            return self._uid in {int(item) for item in scope.get("user_ids") or []}
        if kind == "roles":
            from app.modules.system.user.model import UserRolesModel

            rows = await self.db.scalars(
                select(UserRolesModel.role_id).where(UserRolesModel.user_id == self._uid)
            )
            allowed = {int(item) for item in scope.get("role_ids") or []}
            return bool(allowed.intersection({int(item) for item in rows.all()}))
        return False

    async def _workflow_item(
        self,
        workflow: WorkflowModel,
        *,
        current: WorkflowVersionModel | None,
        draft: WorkflowVersionModel | None,
        stats: dict[int, tuple[int, int]] | None = None,
    ) -> WorkflowListItemSchema:
        count, approved = (stats or {}).get(workflow.id, (0, 0))
        return WorkflowListItemSchema(
            id=workflow.id,
            name=workflow.name,
            description=workflow.description,
            status=workflow.status,
            key=workflow.key,
            category=workflow.category,
            starter_scope=workflow.starter_scope,
            current_version_id=workflow.current_version_id,
            current_version=self._summary(current),
            draft_version=self._summary(draft),
            instance_count_30d=count,
            approved_count_30d=approved,
            created_time=workflow.created_time,
            updated_time=workflow.updated_time,
            rev=workflow.rev or 0,
        )

    async def _detail(self, workflow: WorkflowModel) -> WorkflowDetailSchema:
        current = await self.db.get(WorkflowVersionModel, workflow.current_version_id) if workflow.current_version_id else None
        draft = await self.db.scalar(
            select(WorkflowVersionModel).where(
                WorkflowVersionModel.workflow_id == workflow.id,
                WorkflowVersionModel.status == "draft",
                WorkflowVersionModel.is_deleted.is_(False),
            )
        )
        item = await self._workflow_item(workflow, current=current, draft=draft)
        return WorkflowDetailSchema(
            **item.model_dump(),
            current_definition=current.definition if current else None,
            draft_definition=draft.definition if draft else None,
            draft_layout=draft.layout if draft else None,
        )

    # ── 定义列表/详情 ───────────────────────────────────────────────────
    async def page(
        self,
        page_no: int,
        page_size: int,
        search: WorkflowQueryParam | None = None,
    ) -> PageResultSchema[WorkflowListItemSchema]:
        conditions = [WorkflowModel.is_deleted.is_(False)]
        if search and search.name:
            conditions.append(WorkflowModel.name.like(f"%{search.name}%"))
        if search and search.status is not None:
            conditions.append(WorkflowModel.status == search.status)
        if search and search.category:
            conditions.append(WorkflowModel.category == search.category)
        total = await self.db.scalar(select(func.count()).select_from(WorkflowModel).where(*conditions)) or 0
        rows = (
            await self.db.scalars(
                select(WorkflowModel)
                .where(*conditions)
                .order_by(WorkflowModel.updated_time.desc(), WorkflowModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        ids = [row.id for row in rows]
        current_map: dict[int, WorkflowVersionModel] = {}
        draft_map: dict[int, WorkflowVersionModel] = {}
        if ids:
            versions = (
                await self.db.scalars(
                    select(WorkflowVersionModel)
                    .where(
                        WorkflowVersionModel.workflow_id.in_(ids),
                        WorkflowVersionModel.is_deleted.is_(False),
                    )
                    .order_by(WorkflowVersionModel.id.desc())
                )
            ).all()
            for version in versions:
                bucket = draft_map if version.status == "draft" else current_map
                if version.status == "published" and version.workflow_id not in current_map:
                    bucket[version.workflow_id] = version
                elif version.status == "draft" and version.workflow_id not in draft_map:
                    bucket[version.workflow_id] = version
        since = _now() - timedelta(days=30)
        stats: dict[int, tuple[int, int]] = {}
        if ids:
            rows_stats = await self.db.execute(
                select(
                    WorkflowInstanceModel.workflow_id,
                    func.count(),
                    func.sum(case((WorkflowInstanceModel.status == "completed", 1), else_=0)),
                )
                .where(
                    WorkflowInstanceModel.workflow_id.in_(ids),
                    WorkflowInstanceModel.is_deleted.is_(False),
                    WorkflowInstanceModel.created_time >= since,
                )
                .group_by(WorkflowInstanceModel.workflow_id)
            )
            for row in rows_stats.all():
                stats[row[0]] = (int(row[1] or 0), int(row[2] or 0))
        items = [
            await self._workflow_item(
                row,
                current=current_map.get(row.id),
                draft=draft_map.get(row.id),
                stats=stats,
            )
            for row in rows
        ]
        return PageResultSchema(page_no=page_no, page_size=page_size, total=total, items=items)

    async def detail(self, id: int) -> WorkflowDetailSchema:
        return await self._detail(await self._get_workflow(id))

    # ── 创建/更新/删除/复制 ─────────────────────────────────────────────
    async def create(self, data: WorkflowCreateSchema) -> WorkflowDetailSchema:
        key = f"wf_{uuid.uuid4().hex[:12]}"
        workflow = WorkflowModel(
            name=data.name.strip(),
            description=data.description,
            status=1,
            steps=[],
            key=key,
            category=data.category,
            starter_scope=(data.starter_scope.model_dump() if data.starter_scope else {"scope": "all"}),
            owner_id=data.owner_id or self._uid,
            rev=0,
            created_id=self._uid,
            updated_id=self._uid,
        )
        self.db.add(workflow)
        await self.db.flush()
        definition = _default_definition(key, workflow.name)
        version = WorkflowVersionModel(
            workflow_id=workflow.id,
            version=None,
            status="draft",
            definition=definition.model_dump(mode="json", by_alias=True),
            layout=None,
            checksum=definition_checksum(definition),
            rev=0,
            created_id=self._uid,
            updated_id=self._uid,
        )
        self.db.add(version)
        await self.db.flush()
        return await self._detail(workflow)

    async def update(self, id: int, data: WorkflowUpdateSchema) -> WorkflowDetailSchema:
        workflow = await self._get_workflow(id)
        if data.rev is not None and int(data.rev) != int(workflow.rev or 0):
            raise CustomException(msg="流程已被他人修改，请刷新后重试", code=RET.CONFLICT.code)
        if data.name is not None:
            workflow.name = data.name.strip()
        if data.description is not None:
            workflow.description = data.description
        if data.category is not None:
            workflow.category = data.category
        if data.starter_scope is not None:
            workflow.starter_scope = data.starter_scope.model_dump()
        if data.owner_id is not None:
            workflow.owner_id = data.owner_id
        workflow.rev = int(workflow.rev or 0) + 1
        workflow.updated_id = self._uid
        await self.db.flush()
        return await self._detail(workflow)

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除对象不能为空")
        for id in ids:
            workflow = await self._get_workflow(id)
            count = await self.db.scalar(
                select(func.count())
                .select_from(WorkflowInstanceModel)
                .where(
                    WorkflowInstanceModel.workflow_id == id,
                    WorkflowInstanceModel.is_deleted.is_(False),
                )
            )
            if count:
                raise CustomException(msg=f"流程「{workflow.name}」存在 {count} 个实例，请下线而非删除", code=RET.CONFLICT.code)
            workflow.is_deleted = True
            workflow.deleted_id = self._uid
            workflow.deleted_time = _now()
        await self.db.flush()

    async def duplicate(self, id: int) -> WorkflowDetailSchema:
        source = await self._get_workflow(id)
        if not source.current_version_id:
            raise CustomException(msg="流程尚未发布，无法复制", code=RET.CONFLICT.code)
        current = await self._get_version(source.current_version_id)
        key = f"wf_{uuid.uuid4().hex[:12]}"
        workflow = WorkflowModel(
            name=f"{source.name} 副本"[:64],
            description=source.description,
            status=1,
            steps=[],
            key=key,
            category=source.category,
            starter_scope=source.starter_scope,
            owner_id=self._uid,
            rev=0,
            created_id=self._uid,
            updated_id=self._uid,
        )
        self.db.add(workflow)
        await self.db.flush()
        definition = self._definition_of(current)
        definition.key = key
        definition.name = workflow.name
        version = WorkflowVersionModel(
            workflow_id=workflow.id,
            version=None,
            status="draft",
            definition=definition.model_dump(mode="json", by_alias=True),
            layout=current.layout,
            checksum=definition_checksum(definition),
            rev=0,
            created_id=self._uid,
            updated_id=self._uid,
        )
        self.db.add(version)
        await self.db.flush()
        return await self._detail(workflow)

    # ── 草稿与发布 ─────────────────────────────────────────────────────
    async def _find_draft(self, workflow_id: int) -> WorkflowVersionModel | None:
        return await self.db.scalar(
            select(WorkflowVersionModel).where(
                WorkflowVersionModel.workflow_id == workflow_id,
                WorkflowVersionModel.status == "draft",
                WorkflowVersionModel.is_deleted.is_(False),
            )
        )

    async def ensure_draft(self, workflow_id: int) -> VersionOutSchema:
        workflow = await self._get_workflow(workflow_id)
        draft = await self._find_draft(workflow.id)
        if draft:
            return self._full(draft)
        current = await self.db.get(WorkflowVersionModel, workflow.current_version_id) if workflow.current_version_id else None
        definition = self._definition_of(current) if current else _default_definition(workflow.key or f"wf_{workflow.id}", workflow.name)
        definition.key = workflow.key or definition.key
        definition.name = workflow.name
        draft = WorkflowVersionModel(
            workflow_id=workflow.id,
            version=None,
            status="draft",
            definition=definition.model_dump(mode="json", by_alias=True),
            layout=current.layout if current else None,
            checksum=definition_checksum(definition),
            rev=0,
            created_id=self._uid,
            updated_id=self._uid,
        )
        self.db.add(draft)
        await self.db.flush()
        return self._full(draft)

    async def get_draft(self, version_id: int) -> VersionOutSchema:
        version = await self._get_version(version_id)
        if version.status != "draft":
            raise CustomException(msg="该版本不是草稿", code=RET.CONFLICT.code)
        return self._full(version)

    async def save_draft(self, version_id: int, data: Any) -> VersionOutSchema:
        version = await self._get_version(version_id)
        if version.status != "draft":
            raise CustomException(msg="只有草稿可以编辑", code=RET.CONFLICT.code)
        if int(data.rev) != int(version.rev or 0):
            raise CustomException(msg="草稿已被他人修改，请刷新后重试", code=RET.CONFLICT.code)
        workflow = await self._get_workflow(version.workflow_id)
        definition: WorkflowDefinition = data.definition
        definition.key = workflow.key or definition.key
        definition.name = workflow.name
        version.definition = definition.model_dump(mode="json", by_alias=True)
        version.layout = data.layout
        version.checksum = definition_checksum(definition)
        version.rev = int(version.rev or 0) + 1
        version.updated_id = self._uid
        await self.db.flush()
        return self._full(version)

    async def discard_draft(self, version_id: int) -> None:
        version = await self._get_version(version_id)
        if version.status != "draft":
            raise CustomException(msg="只有草稿可以丢弃", code=RET.CONFLICT.code)
        version.is_deleted = True
        version.deleted_id = self._uid
        version.deleted_time = _now()
        await self.db.flush()

    async def publish(self, workflow_id: int, data: PublishSchema) -> WorkflowDetailSchema:
        workflow = await self._get_workflow(workflow_id, lock=True)
        version = await self._get_version(data.version_id)
        if version.workflow_id != workflow.id or version.status != "draft":
            raise CustomException(msg="草稿不存在或不属于该流程", code=RET.CONFLICT.code)
        if data.draft_rev is not None and int(data.draft_rev) != int(version.rev or 0):
            raise CustomException(msg="草稿已被他人修改，请刷新后重试", code=RET.CONFLICT.code)
        definition = self._definition_of(version)
        await self._assert_valid(definition)
        if not data.change_note.strip():
            raise CustomException(msg="发布说明不能为空", code=RET.UNPROCESSABLE_ENTITY.code)
        if workflow.current_version_id:
            current = await self.db.get(WorkflowVersionModel, workflow.current_version_id)
            if current and current.checksum == version.checksum:
                raise CustomException(msg="内容未变化，无需发布", code=RET.CONFLICT.code)
        max_no = await self.db.scalar(
            select(func.coalesce(func.max(WorkflowVersionModel.version), 0)).where(
                WorkflowVersionModel.workflow_id == workflow.id
            )
        )
        await self.db.execute(
            update(WorkflowVersionModel)
            .where(
                WorkflowVersionModel.workflow_id == workflow.id,
                WorkflowVersionModel.status == "published",
            )
            .values(status="archived")
        )
        version.version = int(max_no or 0) + 1
        version.status = "published"
        version.change_note = data.change_note.strip()
        version.published_at = _now()
        version.published_id = self._uid
        version.updated_id = self._uid
        workflow.current_version_id = version.id
        workflow.status = 0
        workflow.rev = int(workflow.rev or 0) + 1
        workflow.updated_id = self._uid
        await self.db.flush()
        return await self._detail(workflow)

    async def set_online(self, workflow_id: int, online: bool) -> WorkflowDetailSchema:
        workflow = await self._get_workflow(workflow_id)
        if online and not workflow.current_version_id:
            raise CustomException(msg="流程尚未发布，无法上线", code=RET.CONFLICT.code)
        workflow.status = 0 if online else 1
        workflow.rev = int(workflow.rev or 0) + 1
        workflow.updated_id = self._uid
        await self.db.flush()
        return await self._detail(workflow)

    async def versions(self, workflow_id: int) -> list[VersionSummarySchema]:
        await self._get_workflow(workflow_id)
        rows = (
            await self.db.scalars(
                select(WorkflowVersionModel)
                .where(
                    WorkflowVersionModel.workflow_id == workflow_id,
                    WorkflowVersionModel.is_deleted.is_(False),
                )
                .order_by(WorkflowVersionModel.created_time.desc())
            )
        ).all()
        return [summary for summary in (self._summary(row) for row in rows) if summary is not None]

    async def version_detail(self, version_id: int) -> VersionOutSchema:
        return self._full(await self._get_version(version_id))

    async def clone_to_draft(self, version_id: int) -> VersionOutSchema:
        source = await self._get_version(version_id)
        workflow = await self._get_workflow(source.workflow_id)
        definition = self._definition_of(source)
        definition.key = workflow.key or definition.key
        definition.name = workflow.name
        draft = await self._find_draft(workflow.id)
        if draft:
            draft.definition = definition.model_dump(mode="json", by_alias=True)
            draft.layout = source.layout
            draft.checksum = definition_checksum(definition)
            draft.rev = int(draft.rev or 0) + 1
            draft.updated_id = self._uid
        else:
            draft = WorkflowVersionModel(
                workflow_id=workflow.id,
                version=None,
                status="draft",
                definition=definition.model_dump(mode="json", by_alias=True),
                layout=source.layout,
                checksum=definition_checksum(definition),
                rev=0,
                created_id=self._uid,
                updated_id=self._uid,
            )
            self.db.add(draft)
        await self.db.flush()
        return self._full(draft)

    # ── 发起 ───────────────────────────────────────────────────────────
    async def available(self) -> list[WorkflowListItemSchema]:
        rows = (
            await self.db.scalars(
                select(WorkflowModel)
                .where(
                    WorkflowModel.is_deleted.is_(False),
                    WorkflowModel.status == 0,
                    WorkflowModel.current_version_id.is_not(None),
                )
                .order_by(WorkflowModel.updated_time.desc())
            )
        ).all()
        items: list[WorkflowListItemSchema] = []
        for workflow in rows:
            if not await self._is_starter(workflow):
                continue
            current = await self.db.get(WorkflowVersionModel, workflow.current_version_id)
            items.append(await self._workflow_item(workflow, current=current, draft=None))
        return items

    async def form_schema(self, workflow_id: int) -> FormSchemaOut:
        workflow = await self._get_workflow(workflow_id)
        if workflow.status != 0 or not workflow.current_version_id:
            raise CustomException(msg="流程未发布或已下线", code=RET.CONFLICT.code)
        if not await self._is_starter(workflow):
            raise CustomException(msg="你没有发起该流程的权限", code=RET.NO_PERMISSION.code)
        version = await self._get_version(workflow.current_version_id)
        definition = self._definition_of(version)
        return FormSchemaOut(
            workflow_id=workflow.id,
            name=workflow.name,
            key=workflow.key,
            version=version.version,
            fields=[FormFieldSchema(**field.model_dump()) for field in definition.fields],
        )

    async def start(self, workflow_id: int, data: Any) -> InstanceDetailSchema:
        workflow = await self._get_workflow(workflow_id)
        if workflow.status != 0 or not workflow.current_version_id:
            raise CustomException(msg="流程未发布或已下线", code=RET.CONFLICT.code)
        version = await self._get_version(workflow.current_version_id)
        definition = self._definition_of(version)
        try:
            clean, _unknown = validate_and_clean_data(definition, data.data)
        except FieldValidationError as exc:
            raise CustomException(
                msg="表单校验未通过",
                code=RET.UNPROCESSABLE_ENTITY.code,
                data={"issues": [issue.model_dump() for issue in exc.issues]},
            ) from exc
        try:
            instance = await start_instance(
                self.db,
                workflow,
                version,
                definition,
                clean,
                self._actor,
                getattr(data, "request_id", None),
            )
        except WorkflowEngineError as exc:
            raise CustomException(msg=exc.message, code=_engine_code(exc.code)) from exc
        return await self.instance_detail(instance.id)

    # ── 实例 ───────────────────────────────────────────────────────────
    async def _can_view(self, instance: WorkflowInstanceModel) -> bool:
        if self._is_superuser or self._monitor():
            return True
        if instance.created_id == self._uid:
            return True
        found = await self.db.scalar(
            select(WorkflowTaskModel.id).where(
                WorkflowTaskModel.instance_id == instance.id,
                or_(
                    WorkflowTaskModel.assignee_id == self._uid,
                    WorkflowTaskModel.actor_id == self._uid,
                ),
            ).limit(1)
        )
        return found is not None

    async def _get_instance(self, id: int) -> WorkflowInstanceModel:
        instance = await self.db.get(WorkflowInstanceModel, id)
        if instance is None or instance.is_deleted:
            raise CustomException(msg="流程实例不存在", code=RET.NOT_FOUND.code)
        if not await self._can_view(instance):
            raise CustomException(msg="无权查看该流程实例", code=RET.NO_PERMISSION.code)
        return instance

    async def instances_page(
        self,
        page_no: int,
        page_size: int,
        search: InstanceQueryParam | None = None,
    ) -> PageResultSchema[InstanceListItemSchema]:
        conditions = [WorkflowInstanceModel.is_deleted.is_(False)]
        mine = (search.mine if search else "involved") or "involved"
        monitor = self._is_superuser or self._monitor()
        if mine == "created":
            conditions.append(WorkflowInstanceModel.created_id == self._uid)
        elif mine == "all":
            if not monitor:
                conditions.append(
                    or_(
                        WorkflowInstanceModel.created_id == self._uid,
                        select(WorkflowTaskModel.id)
                        .where(
                            WorkflowTaskModel.instance_id == WorkflowInstanceModel.id,
                            or_(
                                WorkflowTaskModel.assignee_id == self._uid,
                                WorkflowTaskModel.actor_id == self._uid,
                            ),
                        )
                        .exists(),
                    )
                )
        else:
            conditions.append(
                or_(
                    WorkflowInstanceModel.created_id == self._uid,
                    select(WorkflowTaskModel.id)
                    .where(
                        WorkflowTaskModel.instance_id == WorkflowInstanceModel.id,
                        or_(
                            WorkflowTaskModel.assignee_id == self._uid,
                            WorkflowTaskModel.actor_id == self._uid,
                        ),
                    )
                    .exists(),
                )
            )
        if search:
            if search.workflow_id:
                conditions.append(WorkflowInstanceModel.workflow_id == search.workflow_id)
            if search.status:
                conditions.append(WorkflowInstanceModel.status == search.status)
            if search.created_id:
                conditions.append(WorkflowInstanceModel.created_id == search.created_id)
            if search.assignee_id:
                conditions.append(
                    select(WorkflowTaskModel.id)
                    .where(
                        WorkflowTaskModel.instance_id == WorkflowInstanceModel.id,
                        WorkflowTaskModel.assignee_id == search.assignee_id,
                    )
                    .exists()
                )
            if search.overdue:
                conditions.append(WorkflowInstanceModel.status == "running")
                conditions.append(WorkflowInstanceModel.due_at.is_not(None))
                conditions.append(WorkflowInstanceModel.due_at < _now())
            if search.failed:
                conditions.append(WorkflowInstanceModel.status == "failed")
            if search.stuck:
                conditions.append(WorkflowInstanceModel.status == "running")
                conditions.append(WorkflowInstanceModel.updated_time < _now() - timedelta(hours=24))
        total = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(*conditions)
        ) or 0
        rows = (
            await self.db.scalars(
                select(WorkflowInstanceModel)
                .where(*conditions)
                .order_by(WorkflowInstanceModel.updated_time.desc(), WorkflowInstanceModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        items = await self._instance_items(rows)
        return PageResultSchema(page_no=page_no, page_size=page_size, total=total, items=items)

    async def _instance_items(self, rows: list[WorkflowInstanceModel]) -> list[InstanceListItemSchema]:
        if not rows:
            return []
        version_ids = {row.version_id for row in rows if row.version_id}
        version_map: dict[int, WorkflowVersionModel] = {}
        if version_ids:
            versions = (
                await self.db.scalars(
                    select(WorkflowVersionModel).where(WorkflowVersionModel.id.in_(version_ids))
                )
            ).all()
            version_map = {version.id: version for version in versions}
        instance_ids = [row.id for row in rows]
        pending = (
            await self.db.scalars(
                select(WorkflowTaskModel)
                .where(
                    WorkflowTaskModel.instance_id.in_(instance_ids),
                    WorkflowTaskModel.status == "pending",
                )
                .order_by(WorkflowTaskModel.id.asc())
            )
        ).all()
        task_map: dict[int, WorkflowTaskModel] = {}
        for task in pending:
            task_map.setdefault(task.instance_id, task)
        names = await self._user_names({row.created_id for row in rows if row.created_id})
        items: list[InstanceListItemSchema] = []
        for row in rows:
            node_name = None
            version = version_map.get(row.version_id or 0)
            if version:
                try:
                    definition = WorkflowDefinition.model_validate(version.definition)
                    node = definition.node(row.current_node_id)
                    node_name = node.name if node else None
                except Exception:
                    node_name = None
            current_task = task_map.get(row.id)
            items.append(
                InstanceListItemSchema(
                    id=row.id,
                    workflow_id=row.workflow_id,
                    workflow_name=row.workflow_name,
                    version=row.version,
                    status=row.status,
                    result=row.result,
                    current_node_id=row.current_node_id,
                    current_node_name=node_name,
                    current_assignee_id=current_task.assignee_id if current_task else None,
                    current_assignee_name=current_task.assignee_name if current_task else None,
                    created_id=row.created_id,
                    created_name=names.get(row.created_id or 0),
                    created_time=row.created_time,
                    updated_time=row.updated_time,
                    started_at=row.started_at,
                    ended_at=row.ended_at,
                    due_at=row.due_at,
                    error_code=row.error_code,
                    error_message=row.error_message,
                )
            )
        return items

    async def _task_out(self, task: WorkflowTaskModel, data: dict | None = None, workflow_id: int | None = None, workflow_name: str | None = None) -> TaskOutSchema:
        due_at = task.due_at
        if due_at is not None and due_at.tzinfo is None:
            due_at = due_at.replace(tzinfo=UTC)
        return TaskOutSchema(
            id=task.id,
            instance_id=task.instance_id,
            workflow_id=workflow_id,
            workflow_name=workflow_name,
            node_id=task.node_id,
            node_name=task.node_name,
            assignee_id=task.assignee_id,
            assignee_name=task.assignee_name,
            actor_id=task.actor_id,
            status=task.status,
            comment=task.comment,
            attempt=task.attempt,
            task_kind=task.task_kind,
            due_at=task.due_at,
            acted_at=task.acted_at,
            created_time=task.created_time,
            data=data,
            overdue=bool(due_at and due_at < _now() and task.status == "pending"),
        )

    async def instance_detail(self, id: int) -> InstanceDetailSchema:
        instance = await self._get_instance(id)
        version = await self.db.get(WorkflowVersionModel, instance.version_id) if instance.version_id else None
        definition = self._definition_of(version) if version else None
        tasks = (
            await self.db.scalars(
                select(WorkflowTaskModel)
                .where(
                    WorkflowTaskModel.instance_id == instance.id,
                    WorkflowTaskModel.is_deleted.is_(False),
                )
                .order_by(WorkflowTaskModel.step_index.asc(), WorkflowTaskModel.attempt.asc())
            )
        ).all()
        events = (
            await self.db.scalars(
                select(WorkflowEventModel)
                .where(WorkflowEventModel.instance_id == instance.id)
                .order_by(WorkflowEventModel.seq.asc())
                .limit(300)
            )
        ).all()
        names = await self._user_names({instance.created_id} if instance.created_id else set())
        task_items = [
            await self._task_out(task, workflow_id=instance.workflow_id, workflow_name=instance.workflow_name)
            for task in tasks
        ]
        pending_mine = next(
            (
                task
                for task in tasks
                if task.status == "pending"
                and (task.assignee_id == self._uid or self._is_superuser)
            ),
            None,
        )
        actions: list[str] = []
        if instance.status == "running" and instance.created_id == self._uid:
            actions.append("withdraw")
        if self._manage() and instance.status in {"running", "failed"}:
            actions.append("cancel")
        if self._manage() and instance.status == "failed":
            actions.append("retry")
        if pending_mine is not None and instance.status == "running":
            actions.extend(["approve", "reject"])
            node = definition.node(pending_mine.node_id) if definition else None
            if node and node.policy and node.policy.allow_transfer:
                actions.append("transfer")
        node_name = None
        if definition:
            node = definition.node(instance.current_node_id)
            node_name = node.name if node else None
        return InstanceDetailSchema(
            id=instance.id,
            workflow_id=instance.workflow_id,
            workflow_name=instance.workflow_name,
            version=instance.version,
            status=instance.status,
            result=instance.result,
            current_node_id=instance.current_node_id,
            current_node_name=node_name,
            current_assignee_id=pending_mine.assignee_id if pending_mine else None,
            current_assignee_name=pending_mine.assignee_name if pending_mine else None,
            created_id=instance.created_id,
            created_name=names.get(instance.created_id or 0),
            created_time=instance.created_time,
            updated_time=instance.updated_time,
            started_at=instance.started_at,
            ended_at=instance.ended_at,
            due_at=instance.due_at,
            error_code=instance.error_code,
            error_message=instance.error_message,
            data=instance.data or {},
            tasks=task_items,
            events=[
                EventOutSchema(
                    id=event.id,
                    seq=event.seq,
                    type=event.type,
                    node_id=event.node_id,
                    task_id=event.task_id,
                    actor_id=event.actor_id,
                    actor_kind=event.actor_kind,
                    payload=event.payload or {},
                    created_time=event.created_time,
                )
                for event in events
            ],
            definition=version.definition if version else None,
            available_actions=actions,
            my_pending_task_id=pending_mine.id if pending_mine else None,
        )

    async def events_page(self, instance_id: int, page_no: int, page_size: int) -> PageResultSchema[EventOutSchema]:
        instance = await self._get_instance(instance_id)
        total = await self.db.scalar(
            select(func.count()).select_from(WorkflowEventModel).where(
                WorkflowEventModel.instance_id == instance.id
            )
        ) or 0
        rows = (
            await self.db.scalars(
                select(WorkflowEventModel)
                .where(WorkflowEventModel.instance_id == instance.id)
                .order_by(WorkflowEventModel.seq.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        items = [
            EventOutSchema(
                id=row.id,
                seq=row.seq,
                type=row.type,
                node_id=row.node_id,
                task_id=row.task_id,
                actor_id=row.actor_id,
                actor_kind=row.actor_kind,
                payload=row.payload or {},
                created_time=row.created_time,
            )
            for row in rows
        ]
        return PageResultSchema(page_no=page_no, page_size=page_size, total=total, items=items)

    async def _run_action(self, action, *args) -> InstanceDetailSchema:
        try:
            instance = await action(*args)
        except WorkflowEngineError as exc:
            raise CustomException(msg=exc.message, code=_engine_code(exc.code)) from exc
        return await self.instance_detail(instance.id if hasattr(instance, "id") else instance.instance_id)

    async def withdraw(self, instance_id: int) -> InstanceDetailSchema:
        return await self._run_action(withdraw_instance, self.db, instance_id, self._actor)

    async def cancel(self, instance_id: int, reason: str) -> InstanceDetailSchema:
        return await self._run_action(cancel_instance, self.db, instance_id, self._actor, reason)

    async def retry(self, instance_id: int, reason: str) -> InstanceDetailSchema:
        return await self._run_action(retry_instance, self.db, instance_id, self._actor, reason)

    async def abnormal(self) -> InstanceAbnormalSchema:
        now = _now()
        overdue = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(
                WorkflowInstanceModel.is_deleted.is_(False),
                WorkflowInstanceModel.status == "running",
                WorkflowInstanceModel.due_at.is_not(None),
                WorkflowInstanceModel.due_at < now,
            )
        ) or 0
        failed = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(
                WorkflowInstanceModel.is_deleted.is_(False),
                WorkflowInstanceModel.status == "failed",
            )
        ) or 0
        stuck = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(
                WorkflowInstanceModel.is_deleted.is_(False),
                WorkflowInstanceModel.status == "running",
                WorkflowInstanceModel.updated_time < now - timedelta(hours=24),
            )
        ) or 0
        return InstanceAbnormalSchema(overdue=overdue, failed=failed, stuck=stuck, total=overdue + failed + stuck)

    # ── 待办 / 已办 ────────────────────────────────────────────────────
    async def _task_rows(self, page_no: int, page_size: int, conditions) -> tuple[list[TaskOutSchema], int]:
        total = await self.db.scalar(
            select(func.count()).select_from(WorkflowTaskModel).where(*conditions)
        ) or 0
        rows = (
            await self.db.scalars(
                select(WorkflowTaskModel)
                .where(*conditions)
                .order_by(
                    WorkflowTaskModel.due_at.is_(None),
                    WorkflowTaskModel.due_at.asc(),
                    WorkflowTaskModel.created_time.asc(),
                )
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        instance_ids = {row.instance_id for row in rows}
        instances = {}
        if instance_ids:
            found = (
                await self.db.scalars(
                    select(WorkflowInstanceModel).where(WorkflowInstanceModel.id.in_(instance_ids))
                )
            ).all()
            instances = {item.id: item for item in found}
        items = []
        for row in rows:
            instance = instances.get(row.instance_id)
            items.append(
                await self._task_out(
                    row,
                    data=instance.data if instance else None,
                    workflow_id=instance.workflow_id if instance else None,
                    workflow_name=instance.workflow_name if instance else None,
                )
            )
        return items, total

    async def pending_tasks(self, page_no: int, page_size: int) -> PageResultSchema[TaskOutSchema]:
        conditions = [
            WorkflowTaskModel.is_deleted.is_(False),
            WorkflowTaskModel.status == "pending",
            WorkflowTaskModel.assignee_id == self._uid,
        ]
        items, total = await self._task_rows(page_no, page_size, conditions)
        return PageResultSchema(page_no=page_no, page_size=page_size, total=total, items=items)

    async def done_tasks(self, page_no: int, page_size: int) -> PageResultSchema[TaskOutSchema]:
        conditions = [
            WorkflowTaskModel.is_deleted.is_(False),
            WorkflowTaskModel.actor_id == self._uid,
            WorkflowTaskModel.status.in_(["approved", "rejected", "transferred"]),
        ]
        total = await self.db.scalar(
            select(func.count()).select_from(WorkflowTaskModel).where(*conditions)
        ) or 0
        rows = (
            await self.db.scalars(
                select(WorkflowTaskModel)
                .where(*conditions)
                .order_by(WorkflowTaskModel.acted_at.desc(), WorkflowTaskModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        instance_ids = {row.instance_id for row in rows}
        instances = {}
        if instance_ids:
            found = (
                await self.db.scalars(
                    select(WorkflowInstanceModel).where(WorkflowInstanceModel.id.in_(instance_ids))
                )
            ).all()
            instances = {item.id: item for item in found}
        items = []
        for row in rows:
            instance = instances.get(row.instance_id)
            items.append(
                await self._task_out(
                    row,
                    data=instance.data if instance else None,
                    workflow_id=instance.workflow_id if instance else None,
                    workflow_name=instance.workflow_name if instance else None,
                )
            )
        return PageResultSchema(page_no=page_no, page_size=page_size, total=total, items=items)

    async def approve_task(self, task_id: int, comment: str | None) -> InstanceDetailSchema:
        try:
            instance = await approve_task(self.db, task_id, self._actor, comment)
        except WorkflowEngineError as exc:
            raise CustomException(msg=exc.message, code=_engine_code(exc.code)) from exc
        return await self.instance_detail(instance.id)

    async def reject_task(self, task_id: int, comment: str) -> InstanceDetailSchema:
        try:
            instance = await reject_task(self.db, task_id, self._actor, comment)
        except WorkflowEngineError as exc:
            raise CustomException(msg=exc.message, code=_engine_code(exc.code)) from exc
        return await self.instance_detail(instance.id)

    async def transfer(self, task_id: int, target_user_id: int, reason: str | None) -> TaskOutSchema:
        try:
            task = await transfer_task(self.db, task_id, self._actor, target_user_id, reason)
        except WorkflowEngineError as exc:
            raise CustomException(msg=exc.message, code=_engine_code(exc.code)) from exc
        instance = await self.db.get(WorkflowInstanceModel, task.instance_id)
        return await self._task_out(
            task,
            data=instance.data if instance else None,
            workflow_id=instance.workflow_id if instance else None,
            workflow_name=instance.workflow_name if instance else None,
        )

    # ── 概览 / 兼容 ────────────────────────────────────────────────────
    async def overview(self) -> WorkflowOverviewSchema:
        workflow_total = await self.db.scalar(
            select(func.count()).select_from(WorkflowModel).where(WorkflowModel.is_deleted.is_(False))
        ) or 0
        workflow_active = await self.db.scalar(
            select(func.count()).select_from(WorkflowModel).where(
                WorkflowModel.is_deleted.is_(False), WorkflowModel.status == 0
            )
        ) or 0
        pending = await self.db.scalar(
            select(func.count()).select_from(WorkflowTaskModel).where(
                WorkflowTaskModel.is_deleted.is_(False),
                WorkflowTaskModel.status == "pending",
                WorkflowTaskModel.assignee_id == self._uid,
            )
        ) or 0
        instance_total = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(
                WorkflowInstanceModel.is_deleted.is_(False)
            )
        ) or 0
        running = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(
                WorkflowInstanceModel.is_deleted.is_(False),
                WorkflowInstanceModel.status == "running",
            )
        ) or 0
        completed = await self.db.scalar(
            select(func.count()).select_from(WorkflowInstanceModel).where(
                WorkflowInstanceModel.is_deleted.is_(False),
                WorkflowInstanceModel.status == "completed",
            )
        ) or 0
        return WorkflowOverviewSchema(
            workflow_total=workflow_total,
            workflow_active=workflow_active,
            pending_tasks=pending,
            instance_total=instance_total,
            running_instances=running,
            completed_instances=completed,
        )


# ── 旧版条件函数兼容（保留给 test_workflow_engine_units）─────────────────
def _value(context: dict, path: str) -> Any:
    current: Any = context
    for part in path.split("."):
        if not isinstance(current, dict):
            return None
        current = current.get(part)
    return current


OPERATORS = {
    "eq": lambda a, b: a == b,
    "ne": lambda a, b: a != b,
    "gt": lambda a, b: a > b,
    "gte": lambda a, b: a >= b,
    "lt": lambda a, b: a < b,
    "lte": lambda a, b: a <= b,
    "contains": lambda a, b: str(b) in str(a),
}


def _condition_matches(context: dict, step: dict) -> bool:
    field = str(step.get("field") or "")
    if not field or not step.get("operator"):
        return False
    left = _value(context, field)
    right = step.get("value")
    fn = OPERATORS.get(str(step.get("operator")))
    if fn is None:
        return False
    if isinstance(left, bool) and isinstance(right, str):
        lowered = right.strip().lower()
        if lowered in {"true", "1", "yes", "是"}:
            right = True
        elif lowered in {"false", "0", "no", "否"}:
            right = False
    elif isinstance(left, (int, float)) and isinstance(right, str):
        try:
            right = int(right)
        except ValueError:
            try:
                right = float(right)
            except ValueError:
                pass
    try:
        return bool(fn(left, right))
    except TypeError:
        return False
