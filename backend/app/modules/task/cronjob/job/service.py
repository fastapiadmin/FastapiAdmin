from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException
from app.utils.common_util import search_to_dict

from .crud import JobCRUD
from .schema import (
    JobOutSchema,
    JobQueryParam,
    SchedulerJobSchema,
    SchedulerStatusSchema,
)


class JobService:
    """调度器监控模块服务层"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def status_counts(self, since: datetime, until: datetime) -> dict[int, int]:
        return await JobCRUD(self.auth, self.db).status_counts(since, until)

    async def get_job_log_detail(self, id: int) -> JobOutSchema:
        obj = await JobCRUD(self.auth, self.db).get_obj_by_id_crud(id=id)
        if not obj:
            raise CustomException(msg="执行日志不存在")
        return JobOutSchema.model_validate(obj)

    async def get_job_log_list(
        self,
        search: JobQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> list[JobOutSchema]:
        if order_by is None:
            order_by = [{"created_time": "desc"}]
        obj_list = await JobCRUD(self.auth, self.db).get_obj_list_crud(search=search_to_dict(search, {}), order_by=order_by)
        return [JobOutSchema.model_validate(obj) for obj in obj_list]

    async def get_job_log_page(
        self,
        page_no: int,
        page_size: int,
        search: JobQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> PageResultSchema[JobOutSchema]:
        offset = (page_no - 1) * page_size
        ob = order_by or [{"created_time": "desc"}]
        return await JobCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=ob,
            search=search_to_dict(search, {}),
            out_schema=JobOutSchema,
        )

    async def delete_job_log(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        await JobCRUD(self.auth, self.db).delete_obj_crud(ids=ids)

    async def clear_job_log(self) -> None:
        await JobCRUD(self.auth, self.db).clear_obj_crud()

    @staticmethod
    def get_scheduler_status() -> SchedulerStatusSchema:
        from dbos import DBOS

        schedules = DBOS.list_schedules()
        return SchedulerStatusSchema(
            status="运行中",
            is_running=True,
            job_count=len(schedules),
            code_exec_enabled=settings.SCHEDULER_ALLOW_CODE_EXEC,
            unschedulable_count=0,
        )

    @staticmethod
    def _next_run(schedule: str) -> str | None:
        from datetime import datetime
        from zoneinfo import ZoneInfo

        from croniter import croniter

        try:
            base = datetime.now(ZoneInfo("Asia/Shanghai"))
            expr = schedule.replace("?", "*")
            return croniter(expr, base, second_at_beginning=True).get_next(datetime).strftime("%Y-%m-%d %H:%M:%S")
        except (KeyError, TypeError, ValueError):
            return None

    @staticmethod
    def get_scheduler_jobs() -> list[SchedulerJobSchema]:
        from dbos import DBOS

        return [
            SchedulerJobSchema(
                id=str(schedule["schedule_name"]),
                name=str(schedule["schedule_name"]),
                trigger=str(schedule["schedule"]),
                next_run_time=JobService._next_run(str(schedule["schedule"])),
                status=0 if schedule.get("status") == "ACTIVE" else 1,
                schedulable=True,
            )
            for schedule in DBOS.list_schedules()
        ]

    @staticmethod
    def _ensure_job_exists(job_id: str) -> None:
        from dbos import DBOS

        if not any(schedule.get("schedule_name") == job_id for schedule in DBOS.list_schedules()):
            raise CustomException(msg=f"任务 {job_id} 不存在或已从 DBOS 调度器移除")

    @staticmethod
    def clear_scheduler_jobs() -> None:
        from dbos import DBOS

        for schedule in DBOS.list_schedules():
            DBOS.delete_schedule(str(schedule["schedule_name"]))

    @staticmethod
    def get_scheduler_console() -> str:
        from dbos import DBOS

        return "\n".join(str(schedule) for schedule in DBOS.list_schedules())

    @staticmethod
    def pause_job(job_id: str) -> None:
        JobService._ensure_job_exists(job_id=job_id)
        from dbos import DBOS

        DBOS.pause_schedule(job_id)

    @staticmethod
    def resume_job(job_id: str) -> None:
        JobService._ensure_job_exists(job_id=job_id)
        from dbos import DBOS

        DBOS.resume_schedule(job_id)

    @staticmethod
    def run_job_now(job_id: str) -> None:
        JobService._ensure_job_exists(job_id=job_id)
        from dbos import DBOS

        DBOS.trigger_schedule(job_id)

    @staticmethod
    def remove_job(job_id: str) -> None:
        JobService._ensure_job_exists(job_id=job_id)
        from dbos import DBOS

        DBOS.delete_schedule(job_id)
