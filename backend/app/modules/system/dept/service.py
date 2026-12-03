from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.base_schema import AuthSchema, BatchSetAvailable
from app.core.exceptions import CustomException
from app.modules.system.user.crud import UserCRUD
from app.modules.system.user.model import UserModel
from app.utils.common_util import (
    format_bound_names,
    get_child_id_map,
    get_child_recursion,
    get_parent_id_map,
    get_parent_recursion,
    search_to_dict,
    traversal_to_tree,
)

from .crud import DeptCRUD
from .schema import (
    DeptCreateSchema,
    DeptOutSchema,
    DeptQueryParam,
    DeptUpdateSchema,
)


class DeptService:
    """部门管理服务

    提供部门 CRUD、树形结构查询、级联启/禁用等业务能力。
    """

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def detail(self, id: int) -> DeptOutSchema:
        dept = await DeptCRUD(self.auth, self.db).get_or_404(id=id)
        dept_out = DeptOutSchema.model_validate(dept)
        if dept.parent_id:
            parent = await DeptCRUD(self.auth, self.db).get(id=dept.parent_id)
            if parent:
                dept_out.parent_name = parent.name
        return dept_out

    async def tree(
        self,
        search: DeptQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> list[dict]:
        dept_list = await DeptCRUD(self.auth, self.db).get_list(search=search_to_dict(search), order_by=order_by)
        dept_dict_list = [DeptOutSchema.model_validate(dept).model_dump() for dept in dept_list]
        return traversal_to_tree(dept_dict_list)

    async def _validate_parent(self, id: int | None, parent_id: int | None) -> None:
        """阻止把部门挂到自己或自己的后代下，避免树形结构成环。"""
        if not parent_id:
            return
        if id is not None and parent_id == id:
            raise CustomException(msg="上级部门不能选择当前部门")
        parent = await DeptCRUD(self.auth, self.db).get(id=parent_id)
        if not parent:
            raise CustomException(msg="上级部门不存在")
        if id is None:
            return
        all_depts = await DeptCRUD(self.auth, self.db).get_list()
        child_id_map = get_child_id_map(model_list=all_depts)
        if parent_id in get_child_recursion(id=id, id_map=child_id_map):
            raise CustomException(msg="上级部门不能选择当前部门的子部门")

    async def _validate_leader(self, leader_id: int | None) -> None:
        if not leader_id:
            return
        leader = await UserCRUD(self.auth, self.db).get(id=leader_id)
        if not leader:
            raise CustomException(msg="部门负责人不存在")
        if leader.status != 0:
            raise CustomException(msg="部门负责人已被禁用")

    async def create(self, data: DeptCreateSchema) -> DeptOutSchema:
        await self._validate_parent(None, data.parent_id)
        await self._validate_leader(data.leader_id)
        crud = DeptCRUD(self.auth, self.db)

        # 软删除保留 code 唯一键：同编码时恢复旧记录，避免重建撞唯一索引。
        deleted = await crud.get(code=data.code, include_deleted=True)
        if deleted:
            if not getattr(deleted, "is_deleted", False):
                raise CustomException(msg="创建失败，编码已存在")
            active_name = await crud.get(name=data.name)
            if active_name and active_name.id != deleted.id:
                raise CustomException(msg="创建失败，该数据已存在")
            restored = await crud.restore(
                id=deleted.id, data=data.model_dump(exclude_none=True)
            )
            return await self.detail(id=restored.id)

        dept = await crud.get(name=data.name)
        if dept:
            raise CustomException(msg="创建失败，该数据已存在")
        obj = await crud.get(code=data.code)
        if obj:
            raise CustomException(msg="创建失败，编码已存在")

        dept = await crud.create(data=data)
        return await self.detail(id=dept.id)

    async def update(self, id: int, data: DeptUpdateSchema) -> DeptOutSchema:
        await DeptCRUD(self.auth, self.db).get_or_404(id=id, msg="更新失败，该数据不存在")
        await self._validate_parent(id, data.parent_id)
        await self._validate_leader(data.leader_id)
        exist_dept = await DeptCRUD(self.auth, self.db).get(name=data.name)
        if exist_dept and exist_dept.id != id:
            raise CustomException(msg="更新失败，名称已存在")
        exist_code = await DeptCRUD(self.auth, self.db).get(code=data.code)
        if exist_code and exist_code.id != id:
            raise CustomException(msg="更新失败，编码已存在")

        await DeptCRUD(self.auth, self.db).update(id=id, data=data)
        return await self.detail(id=id)

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")

        # 获取所有部门列表，用于构建树形关系
        all_depts = await DeptCRUD(self.auth, self.db).get_list()

        # 构建子部门ID映射
        child_id_map = get_child_id_map(model_list=all_depts)
        dept_name_map = {dept.id: dept.name for dept in all_depts}

        user_rows = (
            await self.db.execute(
                select(UserModel.dept_id, UserModel.name, UserModel.username).where(
                    UserModel.dept_id.in_(ids), UserModel.is_deleted.is_(False)
                )
            )
        ).all()
        users_by_dept: dict[int, list[str]] = {}
        for dept_id, name, username in user_rows:
            label = f"{name}({username})" if name and username else (name or username or "未知用户")
            users_by_dept.setdefault(dept_id, []).append(label)

        messages: list[str] = []
        for pid in ids:
            dept_name = dept_name_map.get(pid, str(pid))
            child_names = [dept_name_map.get(cid, str(cid)) for cid in child_id_map.get(pid, [])]
            if child_names:
                messages.append(f"部门「{dept_name}」存在子部门：{format_bound_names(child_names)}")
            if users_by_dept.get(pid):
                messages.append(
                    f"部门「{dept_name}」下存在用户：{format_bound_names(users_by_dept[pid])}"
                )

        if messages:
            raise CustomException(msg="；".join(messages) + "，请先解除绑定")

        await DeptCRUD(self.auth, self.db).delete(ids=ids)

    async def set_available(self, data: BatchSetAvailable) -> None:
        dept_list = await DeptCRUD(self.auth, self.db).get_list()
        total_ids = []

        if data.status == 0:
            id_map = get_parent_id_map(model_list=dept_list)
            for dept_id in data.ids:
                enable_ids = get_parent_recursion(id=dept_id, id_map=id_map)
                total_ids.extend(enable_ids)
        else:
            id_map = get_child_id_map(model_list=dept_list)
            for dept_id in data.ids:
                disable_ids = get_child_recursion(id=dept_id, id_map=id_map)
                total_ids.extend(disable_ids)

        await DeptCRUD(self.auth, self.db).set(ids=total_ids, status=data.status)
