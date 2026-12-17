"""AI 任务结果与附件持久化服务。"""

from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, UploadResponseSchema
from app.core.exceptions import CustomException
from app.modules.common.file.service import FileService
from app.modules.task.ai.management.model import AiWorkflowRunModel
from app.utils.upload_util import UploadUtil

from .crud import ChatSessionCRUD
from .model import AiTaskArtifactModel
from .schema import AiTaskArtifactCreateSchema, AiTaskArtifactOutSchema


class AiTaskArtifactService:
    """任务结果与附件；结果正文落库，附件复用通用上传目录。"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    @property
    def user_id(self) -> int | None:
        return getattr(self.auth.user, "id", None)

    async def _assert_task(self, task_type: str, task_id: str) -> None:
        if task_type == "chat":
            session = await ChatSessionCRUD(self.auth).get_by_id(task_id)
            if session is None:
                raise CustomException(msg="任务不存在或无权访问")
            return
        try:
            run_id = int(task_id)
        except (TypeError, ValueError):
            raise CustomException(msg="工作流运行任务不存在") from None
        stmt = select(AiWorkflowRunModel.id).where(
            AiWorkflowRunModel.id == run_id,
            AiWorkflowRunModel.is_deleted.is_(False),
        )
        if not getattr(self.auth.user, "is_superuser", False):
            stmt = stmt.where(AiWorkflowRunModel.created_id == self.user_id)
        exists = (await self.db.execute(stmt)).scalar_one_or_none()
        if exists is None:
            raise CustomException(msg="工作流运行任务不存在或无权访问")

    async def list(self, task_type: str, task_id: str) -> list[AiTaskArtifactOutSchema]:
        stmt = (
            select(AiTaskArtifactModel)
            .where(
                AiTaskArtifactModel.task_type == task_type,
                AiTaskArtifactModel.task_id == task_id,
                AiTaskArtifactModel.is_deleted.is_(False),
                AiTaskArtifactModel.created_id == self.user_id,
            )
            .order_by(AiTaskArtifactModel.created_time.desc(), AiTaskArtifactModel.id.desc())
            .limit(200)
        )
        rows = (await self.db.execute(stmt)).scalars().all()
        return [AiTaskArtifactOutSchema.model_validate(row) for row in rows]

    async def create_result(self, data: AiTaskArtifactCreateSchema) -> AiTaskArtifactOutSchema:
        await self._assert_task(data.task_type, data.task_id)
        row = AiTaskArtifactModel(
            created_id=self.user_id,
            task_type=data.task_type,
            task_id=data.task_id,
            task_title=(data.task_title or "")[:200] or None,
            name=data.name.strip()[:200],
            kind="result",
            format=data.format,
            content=data.content,
        )
        self.db.add(row)
        await self.db.flush()
        await self.db.refresh(row)
        return AiTaskArtifactOutSchema.model_validate(row)

    async def create_attachment(
        self,
        *,
        task_type: str,
        task_id: str,
        task_title: str | None,
        file: UploadFile,
        base_url: str,
    ) -> AiTaskArtifactOutSchema:
        await self._assert_task(task_type, task_id)
        uploaded: UploadResponseSchema = await FileService.upload_service(
            base_url=base_url,
            file=file,
            upload_type="file",
        )
        row = AiTaskArtifactModel(
            created_id=self.user_id,
            task_type=task_type,
            task_id=task_id,
            task_title=(task_title or "")[:200] or None,
            name=(uploaded.origin_name or uploaded.file_name or "附件")[:200],
            kind="attachment",
            format=Path(file.filename or "").suffix.lstrip(".") or None,
            file_path=uploaded.file_path,
            file_url=uploaded.file_url,
            file_name=uploaded.file_name,
            file_size=getattr(file, "size", None),
        )
        try:
            self.db.add(row)
            await self.db.flush()
            await self.db.refresh(row)
        except Exception:
            # 数据库写入失败时清理刚上传的文件，避免孤儿文件
            if uploaded.file_path:
                UploadUtil.delete_file(Path(uploaded.file_path))
            raise
        return AiTaskArtifactOutSchema.model_validate(row)
