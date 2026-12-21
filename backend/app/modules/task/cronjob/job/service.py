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

    async def get_scheduler_status(self) -> SchedulerStatusSchema:
        from dbos import DBOS

        from app.core.handler_registry import describe_schedulability
        from app.modules.task.cronjob.node.crud import NodeCRUD

        try:
            schedules = DBOS.list_schedules()
        except Exception:  # noqa: BLE001
            schedules = []
            is_running = False
        else:
            is_running = True
        node_schedules = [schedule for schedule in schedules if str(schedule.get("schedule_name") or "").startswith("node-")]
        nodes = await NodeCRUD(self.auth, self.db).get_obj_list_crud(search={"status": 0})
        unschedulable_count = 0
        for node in nodes:
            schedulable, _reason = describe_schedulability(node.func)
            if not schedulable:
                unschedulable_count += 1
        return SchedulerStatusSchema(
            status="运行中" if is_running else "已停止",
            is_running=is_running,
            job_count=len(node_schedules),
            code_exec_enabled=settings.SCHEDULER_ALLOW_CODE_EXEC,
            unschedulable_count=unschedulable_count,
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

        from app.core.handler_registry import describe_schedulability

        jobs: list[SchedulerJobSchema] = []
        for schedule in DBOS.list_schedules():
            name = str(schedule.get("schedule_name") or "")
            # job 表只展示节点调度；清理等系统 schedule 不属于业务调度任务。
            if not name.startswith("node-"):
                continue
            is_active = schedule.get("status") == "ACTIVE"
            context = schedule.get("context")
            func = context.get("func") if isinstance(context, dict) else None
            schedulable, reason = describe_schedulability(func)
            jobs.append(
                SchedulerJobSchema(
                    id=name,
                    name=name,
                    trigger=str(schedule["schedule"]),
                    next_run_time=JobService._next_run(str(schedule["schedule"])) if is_active else None,
                    status=0 if is_active else 1,
                    schedulable=schedulable,
                    unschedulable_reason=None if schedulable else reason,
                )
            )
        return jobs
