import uuid
from datetime import UTC, datetime
from typing import Any

from croniter import croniter
from dbos import DBOS
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, PageResultSchema
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.validator import to_local_datetime
from app.utils.common_util import search_to_dict

from .crud import NodeCRUD
from .model import NodeModel
from .schema import (
    NodeCreateSchema,
    NodeOutSchema,
    NodeQueryParam,
    NodeRunResultSchema,
    NodeUpdateSchema,
)

# DBOS schedule 名 = node-<id>；手动执行也走 DBOS workflow
_MANUAL_JOB_PREFIX = ":manual:"


def _dbos_schedules() -> dict[str, dict[str, Any]]:
    """读取 DBOS schedules；未启动/测试替身环境下返回空。"""
    try:
        from dbos import DBOS

        return {str(item["schedule_name"]): item for item in DBOS.list_schedules()}
    except Exception:  # noqa: BLE001
        return {}


def _next_run_time(schedule: str) -> str | None:
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from croniter import croniter

    try:
        base = datetime.now(ZoneInfo("Asia/Shanghai"))
        return croniter(schedule.replace("?", "*"), base, second_at_beginning=True).get_next(datetime).strftime("%Y-%m-%d %H:%M:%S")
    except (KeyError, TypeError, ValueError):
        return None


class NodeService:
    """节点管理模块服务层"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def options(self) -> list[NodeOutSchema]:
        obj_list = await NodeCRUD(self.auth, self.db).get_obj_list_crud()
        return [NodeOutSchema.model_validate(obj) for obj in obj_list]

    async def detail(self, id: int) -> NodeOutSchema:
        obj = await NodeCRUD(self.auth, self.db).get_obj_by_id_crud(id=id)
        if not obj:
            raise CustomException(msg="该节点不存在")
        out = NodeOutSchema.model_validate(obj)
        await self._enrich_runtime([out])
        return out

    async def get_list(
        self,
        search: NodeQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> list[NodeOutSchema]:
        obj_list = await NodeCRUD(self.auth, self.db).get_obj_list_crud(search=search_to_dict(search, {}), order_by=order_by)
        out_list = [NodeOutSchema.model_validate(obj) for obj in obj_list]
        await self._enrich_runtime(out_list)
        return out_list

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: NodeQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> PageResultSchema[NodeOutSchema]:
        offset = (page_no - 1) * page_size
        result = await NodeCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=order_by or [{"id": "asc"}],
            search=search_to_dict(search, {}),
            out_schema=NodeOutSchema,
        )
        await self._enrich_runtime(list(result.items))
        return result

    async def create(self, data: NodeCreateSchema) -> NodeOutSchema:
        _ensure_dbos_trigger(data.trigger)
        exist_obj = await NodeCRUD(self.auth, self.db).get(name=data.name)
        if exist_obj:
            raise CustomException(msg="创建失败，该节点已存在")

        _validate_node_plan(data.trigger, data.trigger_args)
        if not data.code:
            # code 是模型必填且唯一；未填写时生成稳定可读的任务编码
            data.code = f"job_{uuid.uuid4().hex[:12]}"
        obj = await NodeCRUD(self.auth, self.db).create_obj_crud(data=data)
        if not obj:
            raise CustomException(msg="创建失败")
        # 保存即同步：配置了 cron 则注册/刷新 DBOS schedule
        try:
            register_node_job(obj)
        except (ValueError, CustomException) as e:
            await NodeCRUD(self.auth, self.db).delete_obj_crud(ids=[obj.id])
            raise CustomException(msg=f"创建成功但任务注册失败: {e!s}") from e
        out = NodeOutSchema.model_validate(obj)
        await self._enrich_runtime([out])
        return out

    async def update(self, id: int, data: NodeUpdateSchema) -> NodeOutSchema:
        if data.trigger is not None:
            _ensure_dbos_trigger(data.trigger)
        exist_obj = await NodeCRUD(self.auth, self.db).get_obj_by_id_crud(id=id)
        if not exist_obj:
            raise CustomException(msg="更新失败，该节点不存在")

        # 预先校验新计划参数，避免 DB 更新后注册失败造成定义与调度不一致
        if data.trigger is not None:
            _validate_node_plan(data.trigger, data.trigger_args)

        obj = await NodeCRUD(self.auth, self.db).update_obj_crud(id=id, data=data)
        if not obj:
            raise CustomException(msg="更新失败")
        # 编辑即生效：按最新定义重新注册（代码/参数/计划任一变化都会同步到调度器）
        try:
            register_node_job(obj)
        except (ValueError, CustomException) as e:
            raise CustomException(msg=f"更新成功但任务注册失败: {e!s}") from e
        out = NodeOutSchema.model_validate(obj)
        await self._enrich_runtime([out])
        return out

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        # 先完整校验再注销调度器：避免后续节点不存在时，前面已注销的 schedule
        # 无法随数据库事务一起回滚。
        nodes = []
        for mid in ids:
            exist_obj = await NodeCRUD(self.auth, self.db).get_obj_by_id_crud(id=mid)
            if not exist_obj:
                raise CustomException(msg="删除失败，该节点不存在")
            nodes.append(exist_obj)
        for node in nodes:
            unregister_node_job(node_id=int(node.id))
        await NodeCRUD(self.auth, self.db).delete_obj_crud(ids=ids)

    async def clear(self) -> None:
        # clear 的语义是清空「回收站」里的软删除节点（见 BaseCRUD.clear）；
        # 在用的 schedule 必须在软删除时由 delete 负责，不能在这里连带删除。
        await NodeCRUD(self.auth, self.db).clear_obj_crud()

    async def execute(self, id: int) -> NodeRunResultSchema:
        """手动执行一次：基于节点当前定义创建临时 job，不占用/覆盖正式计划。"""
        obj = await NodeCRUD(self.auth, self.db).get_obj_by_id_crud(id=id)
        if not obj:
            raise CustomException(msg="执行失败，该节点不存在")
        try:
            temp_job_id = run_node_once(node=obj)
        except (ValueError, CustomException) as e:
            raise CustomException(msg=f"执行失败: {e!s}") from e
        return NodeRunResultSchema(job_id=temp_job_id, status="executed", trigger="manual")

    async def batch_set_status(self, ids: list[int], status: int) -> None:
        """批量启停：0=启用 1=停用。启停直接作用于调度器 job（DB 与运行态一致）。"""
        if not ids:
            raise CustomException(msg="请选择要操作的数据")
        for mid in ids:
            obj = await NodeCRUD(self.auth, self.db).get_obj_by_id_crud(id=mid)
            if not obj:
                continue
            if status == 1:
                unregister_node_job(node_id=mid)
            else:
                # 先同步内存中的目标状态；register 会按 node.status 判断是否注册。
                # 若不更新，这里拿到的仍是停用时的旧值，启用会变成再次注销。
                obj.status = status
                try:
                    register_node_job(obj)
                except (ValueError, CustomException) as e:
                    raise CustomException(msg=f"启用任务失败: {e!s}") from e
        await NodeCRUD(self.auth, self.db).set(ids=ids, status=status)

    # ── 运行时信息补充（下次运行/最近运行，来自调度器与执行日志）──────────
    async def _enrich_runtime(self, items: list[NodeOutSchema]) -> None:
        """补充 next_run_time / last_run_time / last_run_status。

        直接查当前请求 db 会话的执行日志表（job_id = 节点 id，含手动执行记录），
        不受 JobCRUD 数据权限模型影响。
        """
        if not items:
            return
        from ..job.model import JobModel  # 延迟导入：避免模块级相互依赖

        node_ids = [str(item.id) for item in items if item.id is not None]
        latest_by_node: dict[str, Any] = {}
        if node_ids:
            latest_times = (
                select(
                    JobModel.job_id.label("job_id"),
                    func.max(JobModel.created_time).label("latest_time"),
                )
                .where(JobModel.job_id.in_(node_ids), JobModel.is_deleted.is_(False))
                .group_by(JobModel.job_id)
                .subquery()
            )
            rows = (
                await self.db.execute(
                    select(JobModel)
                    .join(
                        latest_times,
                        (JobModel.job_id == latest_times.c.job_id)
                        & (JobModel.created_time == latest_times.c.latest_time),
                    )
                    .where(JobModel.is_deleted.is_(False))
                )
            ).scalars().all()
            for row in rows:
                latest_by_node.setdefault(str(row.job_id), row)

        schedules = _dbos_schedules()
        for item in items:
            node_id = str(item.id) if item.id is not None else ""
            schedule = schedules.get(f"node-{node_id}")
            if schedule and schedule.get("status") == "ACTIVE":
                item.next_run_time = _next_run_time(str(schedule.get("schedule") or ""))

            # 可调度状态（t15）：区分「已启用且可执行」与「已启用但当前不会执行」，
            # 并把后者以 WARN 打出（带节点标识），避免升级/开关调整后的静默失效
            from app.core.handler_registry import describe_schedulability

            schedulable, reason = describe_schedulability(item.func)
            item.schedulable = schedulable
            item.unschedulable_reason = None if schedulable else reason
            if not schedulable and item.status == 0:
                _warn_unschedulable_node(node_id=node_id, name=item.name, reason=reason)
            elif schedulable:
                _clear_unschedulable_warning(node_id)
            row = latest_by_node.get(node_id)
            if row:
                item.last_run_time = (to_local_datetime(row.created_time).strftime("%Y-%m-%d %H:%M:%S") if row.created_time and to_local_datetime(row.created_time) else None)
                item.last_run_status = row.status


# 「已启用但不可调度」的告警去重：同一节点 + 同一原因只告警一次，
# 避免列表接口被反复调用时刷屏；节点恢复可调度时清除记录（见 _enrich_runtime）。
_WARNED_UNSCHEDULABLE: dict[str, str] = {}


def _warn_unschedulable_node(*, node_id: str, name: str | None, reason: str | None) -> None:
    """对「已启用但当前不可调度」的节点打一次 WARN（带节点标识与原因）。

    参数:
    - node_id (str): 节点 ID（调度器 job id）。
    - name (str | None): 节点名称。
    - reason (str | None): 不可调度原因。

    返回:
    - None
    """
    text = reason or ""
    if _WARNED_UNSCHEDULABLE.get(node_id) == text:
        return
    _WARNED_UNSCHEDULABLE[node_id] = text
    logger.warning(f"节点任务不可调度（已启用但不会执行）: id={node_id} name={name!r} 原因={reason}")


def _clear_unschedulable_warning(node_id: str) -> None:
    """节点恢复可调度后清除其告警去重记录（下次再失效仍会告警）。

    参数:
    - node_id (str): 节点 ID。

    返回:
    - None
    """
    _WARNED_UNSCHEDULABLE.pop(node_id, None)


# ── NodeModel 封装的调度操作（模块级函数，供 service / 启动自愈复用）────


def _ensure_dbos_trigger(trigger: str | None) -> None:
    """DBOS 模式下只接受 cron；interval/date 不静默降级。"""
    if trigger and trigger != "cron":
        raise CustomException(msg="DBOS 定时调度当前只支持 cron，interval/date 请改用 cron")


def _validate_node_plan(
    trigger: str | None,
    trigger_args: str | None,
) -> None:
    """保存前校验 DBOS cron 表达式。"""
    if not trigger:
        return
    _ensure_dbos_trigger(trigger)
    cron_expr = (trigger_args or "").strip()
    fields = cron_expr.split()
    if len(fields) not in (5, 6):
        raise ValueError("无效的 Cron 表达式，DBOS 使用 5 或 6 段：秒 分 时 日 月 周")
    parsed = [field if field != "?" else "*" for field in fields]
    try:
        iterator = croniter(" ".join(parsed), second_at_beginning=True)
        first = iterator.get_next(datetime)
        second = iterator.get_next(datetime)
    except (KeyError, ValueError):
        raise ValueError(f"Cron表达式不正确: {cron_expr}")
    if (second - first).total_seconds() <= 1:
        raise ValueError("Cron表达式不允许每秒执行，请指定具体秒数")


def register_node_job(node: NodeModel) -> None:
    """按节点持久化计划同步 DBOS schedule。"""
    from .dbos_schedules import sync_node_schedule

    sync_node_schedule(node)
    return None


def unregister_node_job(node_id: int | str) -> None:
    """删除节点的 DBOS schedule（幂等）。"""
    from .dbos_schedules import delete_node_schedule

    delete_node_schedule(int(node_id))


def run_node_once(node: NodeModel) -> str:
    """手动执行一次：创建带独立临时 job id 的一次性任务，不覆盖正式计划。

    执行成功/失败会像正式任务一样写入 task_job 执行日志（job_id 归一到节点 id）。
    """
    if not node.func or not node.func.strip():
        raise ValueError("任务代码块不能为空")
    from app.core.handler_registry import describe_schedulability

    schedulable, reason = describe_schedulability(node.func)
    if not schedulable:
        raise ValueError(reason or "当前任务不可调度")
    from app.modules.task.orchestration.dbos_workflows import scheduled_node

    from .dbos_schedules import _context

    DBOS.start_workflow(scheduled_node, datetime.now(UTC), _context(node, trigger_type="manual"))
    return f"{node.id}{_MANUAL_JOB_PREFIX}{datetime.now():%Y%m%d%H%M%S}"
