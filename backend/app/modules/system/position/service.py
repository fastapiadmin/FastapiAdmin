from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, BatchSetAvailable, PageResultSchema
from app.core.column_permission import apply_column_mask, load_allowed_columns
from app.core.exceptions import CustomException
from app.modules.system.user.model import UserModel, UserPositionsModel
from app.utils.common_util import format_bound_names, search_to_dict
from app.utils.excel_util import ExcelUtil

from .crud import PositionCRUD
from .schema import (
    PositionCreateSchema,
    PositionOutSchema,
    PositionQueryParam,
    PositionUpdateSchema,
)

_POSITION_COLUMN_FIELDS: dict[str, tuple[str, ...]] = {
    "name": ("name",),
    "status": ("status",),
    "order": ("order",),
    "description": ("description",),
    "created_time": ("created_time",),
    "updated_time": ("updated_time",),
    "created_id": ("created_id",),
    "updated_id": ("updated_id",),
}


class PositionService:
    """岗位管理服务

    提供岗位 CRUD、批量启/禁用、Excel 导出等业务能力。
    """

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def detail(self, id: int) -> PositionOutSchema:
        obj = await PositionCRUD(self.auth, self.db).get_or_404(id=id)
        result = PositionOutSchema.model_validate(obj)
        apply_column_mask(result, await load_allowed_columns(self.db, getattr(self.auth, "user", None), "/system/position"), _POSITION_COLUMN_FIELDS)
        return result

    async def get_options(self) -> list[dict[str, Any]]:
        """获取岗位下拉选项，委托给 PositionCRUD"""
        return await PositionCRUD(self.auth, self.db).get_options()

    async def get_list(
        self,
        search: PositionQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> list[PositionOutSchema]:
        position_list = await PositionCRUD(self.auth, self.db).get_list(search=search_to_dict(search), order_by=order_by)
        allowed = await load_allowed_columns(self.db, getattr(self.auth, "user", None), "/system/position")
        result = [PositionOutSchema.model_validate(position) for position in position_list]
        for item in result:
            apply_column_mask(item, allowed, _POSITION_COLUMN_FIELDS)
        return result

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: PositionQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> PageResultSchema[PositionOutSchema]:
        offset = (page_no - 1) * page_size
        page_result = await PositionCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=order_by or [{"id": "asc"}],
            search=search_to_dict(search),
            out_schema=PositionOutSchema,
        )
        if not hasattr(page_result, "items"):
            return page_result
        allowed = await load_allowed_columns(self.db, getattr(self.auth, "user", None), "/system/position")
        for item in page_result.items:
            apply_column_mask(item, allowed, _POSITION_COLUMN_FIELDS)
        return page_result

    async def create(self, data: PositionCreateSchema) -> PositionOutSchema:
        crud = PositionCRUD(self.auth, self.db)

        # 软删除不会释放 code 的唯一约束：同编码的旧记录存在时直接恢复，
        # 否则用户删除后重新创建会撞唯一索引，被误报为“重复”。
        deleted = await crud.get(code=data.code, include_deleted=True)
        if deleted:
            if not getattr(deleted, "is_deleted", False):
                raise CustomException(msg="创建失败，该数据已存在")
            active_name = await crud.get(name=data.name)
            if active_name and active_name.id != deleted.id:
                raise CustomException(msg="创建失败，该数据已存在")
            restored = await crud.restore(
                id=deleted.id, data=data.model_dump(exclude_none=True)
            )
            return await self.detail(id=restored.id)

        position = await crud.get(name=data.name)
        if position:
            raise CustomException(msg="创建失败，该数据已存在")
        new_position = await crud.create(data=data)
        return await self.detail(id=new_position.id)

    async def update(self, id: int, data: PositionUpdateSchema) -> PositionOutSchema:
        _ = await PositionCRUD(self.auth, self.db).get_or_404(id=id, msg="更新失败，该数据不存在")
        exist_position = await PositionCRUD(self.auth, self.db).get(name=data.name)
        if exist_position and exist_position.id != id:
            raise CustomException(msg="更新失败，名称已存在")
        await PositionCRUD(self.auth, self.db).update(id=id, data=data)
        return await self.detail(id=id)

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        positions = await PositionCRUD(self.auth, self.db).get_list(search={"id": ("in", ids)})
        position_map = {p.id: p for p in positions}
        for pid in ids:
            if pid not in position_map:
                raise CustomException(msg="删除失败，该数据不存在")

        position_name_map = {position.id: position.name for position in positions}
        rows = (
            await self.db.execute(
                select(
                    UserPositionsModel.position_id,
                    UserModel.name,
                    UserModel.username,
                )
                .join(UserModel, UserModel.id == UserPositionsModel.user_id)
                .where(
                    UserPositionsModel.position_id.in_(ids),
                    UserModel.is_deleted.is_(False),
                )
            )
        ).all()
        users_by_position: dict[int, list[str]] = {}
        for position_id, name, username in rows:
            label = f"{name}({username})" if name and username else (name or username or "未知用户")
            users_by_position.setdefault(position_id, []).append(label)

        messages: list[str] = []
        for position_id, users in users_by_position.items():
            position_name = position_name_map.get(position_id, str(position_id))
            messages.append(
                f"岗位「{position_name}」已分配给用户：{format_bound_names(users)}"
            )
        if messages:
            raise CustomException(msg="；".join(messages) + "，请先解除用户岗位绑定")

        await PositionCRUD(self.auth, self.db).delete(ids=ids)

    async def set_available(self, data: BatchSetAvailable) -> None:
        positions = await PositionCRUD(self.auth, self.db).get_list(search={"id": ("in", data.ids)})
        position_map = {p.id: p for p in positions}
        for pid in data.ids:
            if pid not in position_map:
                raise CustomException(msg="该数据不存在")
        await PositionCRUD(self.auth, self.db).set(ids=data.ids, status=data.status)

    @staticmethod
    async def export_list(position_list: list[dict]) -> bytes:
        mapping_dict = {
            "id": "编号",
            "name": "岗位名称",
            "order": "显示顺序",
            "status": "状态",
            "description": "备注",
            "created_time": "创建时间",
            "updated_time": "更新时间",
            "created_id": "创建者ID",
            "updated_id": "更新者ID",
        }
        data = position_list.copy()
        for item in data:
            item["status"] = "启用" if item.get("status") == 0 else "停用"
            item["creator"] = item.get("created_by", {}).get("name", "未知") if isinstance(item.get("created_by"), dict) else "未知"
        return await ExcelUtil.aexport_list2excel(list_data=data, mapping_dict=mapping_dict)
