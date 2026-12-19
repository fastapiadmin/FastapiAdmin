from __future__ import annotations

import asyncio
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.response import SuccessResponse  # noqa: F401  (保持模块导入习惯)
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException

from .graph_validation import GraphValidationError, validate_graph
from .model import OrchestrationApprovalModel, OrchestrationModel, OrchestrationRunModel
from .schema import (
    ApprovalRequestSchema,
    ApprovalSignalSchema,
    GraphSchema,
    OrchestrationApprovalRecordSchema,
    OrchestrationCreateSchema,
    OrchestrationDetailSchema,
    OrchestrationListItemSchema,
    OrchestrationQueryParam,
    OrchestrationRunRecordSchema,
    OrchestrationRunResultSchema,
    OrchestrationRunStatusSchema,
    OrchestrationStartSchema,
    OrchestrationUpdateSchema,
    PendingApprovalSchema,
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
        if any(node.type == "approval" for node in graph.nodes):
            raise CustomException(msg="该编排包含人工审批节点，请使用异步启动并等待审批")
        try:
            from .dbos_workflows import start_canvas_run, wait_canvas_run

            workflow_id = start_canvas_run(graph.model_dump(), self._auth_payload())
            # 等待工作流期间不占着请求数据库连接/事务：提交后连接归还连接池，
            # 结果写入时由同一个会话自动开启下一轮事务。
            await self.db.commit()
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

    async def start(self, id: int) -> OrchestrationStartSchema:
        """异步启动画布，立即返回 DBOS workflow ID，供审批/轮询使用。"""
        row = await self._get(id)
        graph = self._graph(row)
        errors = validate_graph(graph, strict=True)
        if errors:
            raise CustomException(msg="运行前校验未通过：" + "；".join(errors[:8]))
        run = OrchestrationRunModel(
            orchestration_id=row.id,
            orchestration_name=row.name,
            status="running",
            node_results=[],
            logs=[],
            started_at=datetime.now(UTC),
            duration_ms=0,
        )
        self.db.add(run)
        await self.db.flush()
        # 必须先提交运行记录，DBOS workflow 的 persist step 才能在自己的会话里看到它。
        await self.db.commit()
        try:
            from .dbos_workflows import start_canvas_run

            workflow_id = start_canvas_run(graph.model_dump(), self._auth_payload(), run.id)
        except CustomException:
            raise
        except Exception as exc:  # noqa: BLE001
            run.status = "failed"
            run.error = str(exc)
            run.ended_at = datetime.now(UTC)
            await self.db.commit()
            raise CustomException(msg=f"启动 DBOS workflow 失败：{exc}") from exc
        run.dbos_workflow_id = workflow_id
        await self.db.commit()
        return OrchestrationStartSchema(
            run_id=run.id,
            orchestration_id=row.id,
            dbos_workflow_id=workflow_id,
            status=run.status,
        )

    async def cancel_run(self, run_id: int) -> None:
        """取消运行中的编排，并把业务运行记录更新为 cancelled。"""
        from .dbos_workflows import cancel_dbos_workflow

        run = await self.db.get(OrchestrationRunModel, run_id)
        if run is None:
            raise CustomException(msg="运行记录不存在")
        if run.status != "running":
            raise CustomException(msg="运行已结束，不能取消")
        if not run.dbos_workflow_id:
            raise CustomException(msg="运行尚未关联 DBOS workflow")
        await asyncio.to_thread(cancel_dbos_workflow, run.dbos_workflow_id)
        ended = datetime.now(UTC)
        run.status = "cancelled"
        run.error = "运行已由用户取消"
        run.ended_at = ended
        if run.started_at:
            run.duration_ms = max(0, int((ended - run.started_at).total_seconds() * 1000))
        orchestration = await self.db.get(OrchestrationModel, run.orchestration_id)
        if orchestration is not None:
            orchestration.last_run_id = run.id
            orchestration.last_run_status = run.status
            orchestration.last_run_at = ended
        await self.db.flush()

    async def run_status(self, run_id: int) -> OrchestrationRunStatusSchema:
        """查询异步运行状态以及当前待审批请求。"""
        run = await self.db.get(OrchestrationRunModel, run_id)
        if run is None:
            raise CustomException(msg="运行记录不存在")
        pending = None
        if run.status == "running" and run.dbos_workflow_id:
            from .dbos_workflows import dbos_approval_request

            pending = await asyncio.to_thread(dbos_approval_request, run.dbos_workflow_id)
        return OrchestrationRunStatusSchema(
            run_id=run.id,
            orchestration_id=run.orchestration_id,
            status=run.status,
            duration_ms=run.duration_ms,
            dbos_workflow_id=run.dbos_workflow_id,
            nodes=[RunNodeResultSchema.model_validate(item) for item in (run.node_results or [])],
            logs=list(run.logs or []),
            error=run.error,
            started_at=run.started_at,
            ended_at=run.ended_at,
            pending_approval=ApprovalRequestSchema.model_validate(pending) if pending else None,
        )

    async def pending_approvals(self, limit: int = 100) -> list[PendingApprovalSchema]:
        """列出所有当前等待人工审批的运行。"""
        from .dbos_workflows import dbos_approval_request

        rows = (
            await self.db.scalars(
                select(OrchestrationRunModel)
                .where(
                    OrchestrationRunModel.status == "running",
                    OrchestrationRunModel.dbos_workflow_id.is_not(None),
                    OrchestrationRunModel.is_deleted.is_(False),
                )
                .order_by(OrchestrationRunModel.id.desc())
                .limit(min(max(limit, 1), 200))
            )
        ).all()
        result: list[PendingApprovalSchema] = []
        for row in rows:
            pending = await asyncio.to_thread(dbos_approval_request, row.dbos_workflow_id)
            if not pending:
                continue
            result.append(
                PendingApprovalSchema(
                    run_id=row.id,
                    orchestration_id=row.orchestration_id,
                    orchestration_name=row.orchestration_name,
                    dbos_workflow_id=row.dbos_workflow_id,
                    started_at=row.started_at,
                    node_id=str(pending.get("node_id", "")),
                    label=pending.get("label"),
                    description=pending.get("description"),
                    timeout_seconds=pending.get("timeout_seconds"),
                )
            )
        return result

    async def approve(self, workflow_id: str, data: ApprovalSignalSchema) -> None:
        """向人工审批节点发送通过/拒绝 Signal，并记录审批决定。"""
        from .dbos_workflows import dbos_approval_request, dbos_workflow_status, send_approval_signal

        status = await asyncio.to_thread(dbos_workflow_status, workflow_id)
        if status is None:
            raise CustomException(msg="DBOS workflow 不存在")
        if status.get("status") in {
            "SUCCESS",
            "ERROR",
            "CANCELLED",
            "MAX_RECOVERY_ATTEMPTS_EXCEEDED",
        }:
            raise CustomException(msg="DBOS workflow 已结束，不能再审批")
        pending = await asyncio.to_thread(dbos_approval_request, workflow_id)
        if not pending or str(pending.get("node_id", "")) != data.node_id:
            raise CustomException(msg="当前审批请求不存在或已处理")
        operator = self.auth.user.username if self.auth.user else None
        await asyncio.to_thread(
            send_approval_signal,
            workflow_id,
            data.node_id,
            data.approved,
            data.comment,
            operator,
        )
        run = await self.db.scalar(
            select(OrchestrationRunModel)
            .where(OrchestrationRunModel.dbos_workflow_id == workflow_id)
            .order_by(OrchestrationRunModel.id.desc())
            .limit(1)
        )
        self.db.add(
            OrchestrationApprovalModel(
                orchestration_id=run.orchestration_id if run else None,
                orchestration_name=run.orchestration_name if run else None,
                run_id=run.id if run else None,
                dbos_workflow_id=workflow_id,
                node_id=data.node_id,
                node_label=pending.get("label"),
                approved=bool(data.approved),
                comment=data.comment,
                operator_id=self.uid or None,
                operator_name=operator,
                decided_at=datetime.now(UTC),
            )
        )
        await self.db.flush()

    async def approval_history(
        self, page_no: int, page_size: int
    ) -> PageResultSchema[OrchestrationApprovalRecordSchema]:
        """分页查询审批决定记录。"""
        conditions = [OrchestrationApprovalModel.is_deleted.is_(False)]
        total = (
            await self.db.scalar(
                select(func.count()).select_from(OrchestrationApprovalModel).where(*conditions)
            )
            or 0
        )
        rows = (
            await self.db.scalars(
                select(OrchestrationApprovalModel)
                .where(*conditions)
                .order_by(OrchestrationApprovalModel.id.desc())
                .offset((page_no - 1) * page_size)
                .limit(page_size)
            )
        ).all()
        return PageResultSchema(
            items=[OrchestrationApprovalRecordSchema.model_validate(row) for row in rows],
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
