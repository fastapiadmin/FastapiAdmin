from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import SuccessResponse  # noqa: F401  (保持模块导入习惯)
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException

from .graph_validation import GraphValidationError, validate_graph
from .model import OrchestrationModel, OrchestrationRunModel
from .schema import (
    GraphSchema,
    OrchestrationCreateSchema,
    OrchestrationDetailSchema,
    OrchestrationListItemSchema,
    OrchestrationQueryParam,
    OrchestrationRunRecordSchema,
    OrchestrationRunResultSchema,
    OrchestrationUpdateSchema,
    RunNodeResultSchema,
)


class OrchestrationService:
    """任务编排定义/执行服务。"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db
        self.uid = int(auth.user.id) if auth.user and auth.user.id else 0

    def _auth_payload(self) -> dict:
        """只传递执行所需的用户字段，不把完整 AuthSchema 写进 DBOS 输入。"""
        return {
            "user": self.auth.user.model_dump() if self.auth.user else {},
            "permissions": list(self.auth.permissions),
            "menu_ids": list(self.auth.menu_ids),
        }

    # ── 读取 ────────────────────────────────────────────────────────────
    def _graph(self, row: OrchestrationModel) -> GraphSchema:
        try:
            return GraphSchema.model_validate(row.graph or {"nodes": [], "edges": []})
        except CustomException:
            raise
        except Exception as exc:  # noqa: BLE001
            raise CustomException(msg=f"编排「{row.name}」的画布数据已损坏：{exc}") from exc

    def _item(self, row: OrchestrationModel) -> OrchestrationListItemSchema:
        graph = self._graph(row)
        return OrchestrationListItemSchema(
            id=row.id,
            uuid=row.uuid,
            created_time=row.created_time,
            updated_time=row.updated_time,
            name=row.name,
            description=row.description,
            status=row.status,
            node_count=len(graph.nodes),
            edge_count=len(graph.edges),
            last_run_at=row.last_run_at,
            last_run_status=row.last_run_status,
            rev=row.rev,
        )

    async def page(
        self, page_no: int, page_size: int, search: OrchestrationQueryParam | None = None
    ) -> PageResultSchema[OrchestrationListItemSchema]:
        conditions = [OrchestrationModel.is_deleted.is_(False)]
        if search and search.name:
            conditions.append(OrchestrationModel.name.like(f"%{search.name.strip()}%"))
        if search and search.status is not None:
            conditions.append(OrchestrationModel.status == search.status)
        total = await self.db.scalar(select(func.count()).select_from(OrchestrationModel).where(*conditions)) or 0
        rows = (
            await self.db.scalars(
                select(OrchestrationModel)
                .where(*conditions)
                .order_by(OrchestrationModel.updated_time.desc(), OrchestrationModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return PageResultSchema(
            items=[self._item(row) for row in rows],
            total=total,
            page_no=page_no,
            page_size=page_size,
        )

    async def _get(self, id: int) -> OrchestrationModel:
        row = await self.db.get(OrchestrationModel, id)
        if not row or row.is_deleted:
            raise CustomException(msg="编排不存在或已删除")
        return row

    async def detail(self, id: int) -> OrchestrationDetailSchema:
        row = await self._get(id)
        item = self._item(row)
        return OrchestrationDetailSchema(**item.model_dump(), graph=self._graph(row))

    # ── 写入 ────────────────────────────────────────────────────────────
    def _validate_for_save(self, graph: GraphSchema) -> None:
        errors = validate_graph(graph, strict=False)
        if errors:
            raise CustomException(msg="画布结构不合法：" + "；".join(errors[:6]))

    async def _ensure_name(self, name: str, exclude_id: int | None = None) -> None:
        conditions = [OrchestrationModel.is_deleted.is_(False), OrchestrationModel.name == name]
        if exclude_id:
            conditions.append(OrchestrationModel.id != exclude_id)
        exists = await self.db.scalar(select(OrchestrationModel.id).where(*conditions).limit(1))
        if exists:
            raise CustomException(msg="同名编排已存在，请换一个名称")

    async def create(self, data: OrchestrationCreateSchema) -> OrchestrationDetailSchema:
        await self._ensure_name(data.name)
        self._validate_for_save(data.graph)
        row = OrchestrationModel(
            name=data.name,
            description=data.description,
            graph=data.graph.model_dump(),
            status=data.status,
            rev=0,
        )
        self.db.add(row)
        await self.db.flush()
        return await self.detail(row.id)

    async def update(self, id: int, data: OrchestrationUpdateSchema) -> OrchestrationDetailSchema:
        row = await self._get(id)
        if data.rev is not None and data.rev != row.rev:
            raise CustomException(msg="编排已被其他人修改，请刷新后再保存")
        await self._ensure_name(data.name, exclude_id=id)
        self._validate_for_save(data.graph)
        row.name = data.name
        row.description = data.description
        row.graph = data.graph.model_dump()
        row.status = data.status
        row.rev += 1
        await self.db.flush()
        return await self.detail(row.id)

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="请选择要删除的编排")
        rows = (
            await self.db.scalars(
                select(OrchestrationModel).where(
                    OrchestrationModel.id.in_(ids), OrchestrationModel.is_deleted.is_(False)
                )
            )
        ).all()
        if not rows:
            raise CustomException(msg="编排不存在或已删除")
        now = datetime.now(UTC)
        for row in rows:
            row.is_deleted = True
            row.deleted_time = now
        await self.db.flush()

    # ── 运行 ────────────────────────────────────────────────────────────
    async def run(self, id: int) -> OrchestrationRunResultSchema:
        row = await self._get(id)
        graph = self._graph(row)
        errors = validate_graph(graph, strict=True)
        if errors:
            raise CustomException(msg="运行前校验未通过：" + "；".join(errors[:8]))
        try:
            from .dbos_workflows import start_canvas_run, wait_canvas_run

            workflow_id = start_canvas_run(graph.model_dump(), self._auth_payload())
            result = await asyncio.to_thread(wait_canvas_run, workflow_id)
        except GraphValidationError as exc:
            raise CustomException(msg="运行前校验未通过：" + "；".join(exc.errors[:8])) from exc
        run = OrchestrationRunModel(
            orchestration_id=row.id,
            orchestration_name=row.name,
            status=result["status"],
            node_results=result["nodes"],
            logs=result["logs"],
            error=result["error"],
            started_at=result["started_at"],
            ended_at=result["ended_at"],
            duration_ms=result["duration_ms"],
            dbos_workflow_id=workflow_id,
        )
        self.db.add(run)
        await self.db.flush()
        row.last_run_at = result["ended_at"]
        row.last_run_status = result["status"]
        row.last_run_id = run.id
        await self.db.flush()
        return OrchestrationRunResultSchema(
            run_id=run.id,
            orchestration_id=row.id,
            status=result["status"],
            duration_ms=result["duration_ms"],
            dbos_workflow_id=workflow_id,
            nodes=[RunNodeResultSchema(**node) for node in result["nodes"]],
            logs=result["logs"],
            error=result["error"],
            started_at=result["started_at"],
            ended_at=result["ended_at"],
        )

    async def runs(
        self, orchestration_id: int, page_no: int, page_size: int
    ) -> PageResultSchema[OrchestrationRunRecordSchema]:
        await self._get(orchestration_id)
        conditions = [OrchestrationRunModel.orchestration_id == orchestration_id]
        total = await self.db.scalar(select(func.count()).select_from(OrchestrationRunModel).where(*conditions)) or 0
        rows = (
            await self.db.scalars(
                select(OrchestrationRunModel)
                .where(*conditions)
                .order_by(OrchestrationRunModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return PageResultSchema(
            items=[OrchestrationRunRecordSchema.model_validate(row) for row in rows],
            total=total,
            page_no=page_no,
            page_size=page_size,
        )

    async def workflow_status(self, workflow_id: str) -> dict:
        from .dbos_workflows import dbos_workflow_status

        data = await asyncio.to_thread(dbos_workflow_status, workflow_id)
        if data is None:
            raise CustomException(msg="DBOS workflow 不存在")
        return data

    async def cancel_workflow(self, workflow_id: str) -> None:
        from .dbos_workflows import cancel_dbos_workflow

        await asyncio.to_thread(cancel_dbos_workflow, workflow_id)


    @staticmethod
    def handlers() -> dict:
        from app.core.handler_registry import list_handlers

        return list_handlers(include_async=True, include_scheduled=False)
