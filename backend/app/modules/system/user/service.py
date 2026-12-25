import json
from collections.abc import Sequence
from datetime import datetime
from typing import Any

from fastapi import UploadFile
from sqlalchemy import text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.setting import settings
from app.core.base_schema import AuthSchema, BatchSetAvailable, CoreUserSchema, PageResultSchema
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.permission import collect_role_permissions
from app.core.permission_cache import clear_permission_cache
from app.modules.system.dept.crud import DeptCRUD
from app.modules.system.dept.model import DeptModel
from app.modules.system.menu.crud import MenuCRUD
from app.modules.system.menu.schema import MenuOutSchema, MenuTreeOutSchema
from app.modules.system.position.crud import PositionCRUD
from app.modules.system.role.crud import RoleCRUD
from app.utils.common_util import search_to_dict, traversal_to_tree
from app.utils.excel_util import ExcelUtil
from app.utils.password_util import PwdUtil

from .crud import UserCRUD
from .model import UserModel
from .schema import (
    CurrentUserOutSchema,
    CurrentUserUpdateSchema,
    ResetPasswordSchema,
    UserChangePasswordSchema,
    UserCreateSchema,
    UserForgetPasswordSchema,
    UserOutSchema,
    UserQueryParam,
    UserRegisterSchema,
    UserUpdateSchema,
)

# 用户管理列表/详情预加载
_USER_PRELOAD = ["dept", "roles", "positions"]

# 单次批量导入上限：避免超大文件长时间占用请求与数据库事务
_USER_IMPORT_MAX_ROWS = 1000

# 当前用户信息预加载：需完整嵌套关联
_USER_CURRENT_PRELOAD = ["dept", "positions", "roles.menus", "roles.depts"]

# 列权限 key -> 响应字段；未授权时置空，避免只靠前端隐藏
_USER_COLUMN_FIELDS: dict[str, tuple[str, ...]] = {
    "avatar": ("avatar",),
    "username": ("username",),
    "name": ("name",),
    "status": ("status",),
    "dept": ("dept_id", "dept_name"),
    "gender": ("gender",),
    "created_time": ("created_time",),
}


class UserService:
    """用户管理服务"""

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def summary_counts(self, since: datetime, until: datetime) -> dict[str, int]:
        """仅对可见列发起统计，所有计数沿用列表的数据范围。"""
        allowed = await self._allowed_user_columns()
        crud = UserCRUD(self.auth, self.db)
        counts = {"total": await crud.count()}
        if allowed is None or "status" in allowed:
            counts["enabled"] = await crud.count(status=("eq", 0))
            counts["disabled"] = await crud.count(status=("eq", 1))
        if allowed is None or "created_time" in allowed:
            counts["new_in_window"] = await crud.count(created_time=("between", (since, until)))
        return counts

    async def _allowed_user_columns(self) -> set[str] | None:
        """读取当前用户角色在 /system/user 的列权限；None 表示不限制。"""
        user = getattr(self.auth, "user", None)
        if getattr(user, "is_superuser", False):
            return None
        if not hasattr(self.db, "execute") or not getattr(user, "id", None):
            return None
        rows = (
            await self.db.execute(
                text(
                    "SELECT r.column_permissions FROM sys_role r "
                    "JOIN sys_user_roles ur ON ur.role_id = r.id "
                    "WHERE ur.user_id = :uid AND r.status = 0 AND r.is_deleted = false"
                ),
                {"uid": user.id},
            )
        ).all()
        allowed: set[str] = set()
        configured = False
        for (value,) in rows:
            if isinstance(value, str):
                try:
                    value = json.loads(value)
                except (TypeError, ValueError):
                    continue
            if not isinstance(value, dict) or "/system/user" not in value:
                continue
            configured = True
            columns = value.get("/system/user") or []
            if isinstance(columns, list):
                allowed.update(str(item) for item in columns)
        return allowed if configured else None

    @staticmethod
    def _filter_user_columns(item: UserOutSchema, allowed: set[str] | None) -> None:
        if allowed is None:
            return
        for key, fields in _USER_COLUMN_FIELDS.items():
            if key in allowed:
                continue
            for field in fields:
                if hasattr(item, field):
                    setattr(item, field, None)

    async def detail(self, id: int) -> UserOutSchema:
        user = await UserCRUD(self.auth, self.db).get_or_404(id=id, preload=_USER_PRELOAD)
        result = UserOutSchema.model_validate(user)
        if user.dept:
            result.dept_name = user.dept.name
        result.role_ids = [r.id for r in user.roles]
        result.position_ids = [p.id for p in user.positions]
        self._filter_user_columns(result, await self._allowed_user_columns())
        return result

    async def get_list(
        self,
        search: UserQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> list[UserOutSchema]:
        user_list = await UserCRUD(self.auth, self.db).get_list(search=search_to_dict(search), order_by=order_by, preload=_USER_PRELOAD)
        result = [UserOutSchema.model_validate(user) for user in user_list]
        for user, item in zip(user_list, result, strict=True):
            if user.dept:
                item.dept_name = user.dept.name
            item.role_ids = [r.id for r in user.roles]
            item.position_ids = [p.id for p in user.positions]
        allowed = await self._allowed_user_columns()
        for item in result:
            self._filter_user_columns(item, allowed)
        return result

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: UserQueryParam | None = None,
        order_by: list[dict[str, str]] | None = None,
    ) -> PageResultSchema[UserOutSchema]:
        offset = (page_no - 1) * page_size
        page_result = await UserCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=order_by or [{"id": "asc"}],
            search=search_to_dict(search),
            preload=_USER_PRELOAD,
        )
        items: list[UserOutSchema] = []
        for user in page_result.items:
            item = UserOutSchema.model_validate(user)
            if user.dept:
                item.dept_name = user.dept.name
            item.role_ids = [r.id for r in user.roles]
            item.position_ids = [p.id for p in user.positions]
            items.append(item)
        allowed = await self._allowed_user_columns()
        for item in items:
            self._filter_user_columns(item, allowed)
        page_result.items = items
        return page_result  # type: ignore[return-value]

    async def create(self, data: UserCreateSchema) -> UserOutSchema:
        if data.is_superuser:
            raise CustomException(msg="不允许创建超级管理员")
        if await UserCRUD(self.auth, self.db).get(username=data.username):
            raise CustomException(msg="已存在相同用户名称的账号")
        if await UserCRUD(self.auth, self.db).get(
            username=data.username, include_deleted=True
        ):
            raise CustomException(msg="该账号已被删除，请使用其他账号或先恢复账号")

        if data.dept_id and not await DeptCRUD(self.auth, self.db).get(id=data.dept_id):
            raise CustomException(msg="该数据不存在")

        if data.password:
            data.password = await PwdUtil.ahash_password(password=data.password)

        create_data = data.model_dump(exclude_none=True, exclude={"role_ids", "position_ids"})
        new_user = await UserCRUD(self.auth, self.db).create(data=create_data)
        await self._set_user_roles(user_ids=[new_user.id], role_ids=data.role_ids or [])
        await self._set_user_positions(user_ids=[new_user.id], position_ids=data.position_ids or [])
        return await self.detail(id=new_user.id)

    async def update(self, id: int, data: UserUpdateSchema) -> UserOutSchema:
        if data.username:
            if exist_user := await UserCRUD(self.auth, self.db).get(username=data.username):
                if exist_user.id != id:
                    raise CustomException(msg="更新失败，账号已存在")

        if data.mobile:
            if exist_mobile := await UserCRUD(self.auth, self.db).get(mobile=data.mobile):
                if exist_mobile.id != id:
                    raise CustomException(msg="该数据已存在")
        if data.email:
            if exist_email := await UserCRUD(self.auth, self.db).get(email=data.email):
                if exist_email.id != id:
                    raise CustomException(msg="该数据已存在")

        if data.dept_id:
            dept = await DeptCRUD(self.auth, self.db).get(id=data.dept_id)
            if not dept:
                raise CustomException(msg="该数据不存在")
            if dept.status == 1:
                raise CustomException(msg="部门已被禁用")

        update_data = data.model_dump(exclude_unset=True, exclude_none=True, exclude={"role_ids", "position_ids"})
        await UserCRUD(self.auth, self.db).update(id=id, data=update_data)
        await self._set_user_roles(user_ids=[id], role_ids=data.role_ids or [], clear_when_empty=True)
        await self._set_user_positions(user_ids=[id], position_ids=data.position_ids or [], clear_when_empty=True)
        await clear_permission_cache(user_id=id)

        return await self.detail(id=id)

    async def delete(self, ids: list[int]) -> None:
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        users = await UserCRUD(self.auth, self.db).get_list(search={"id": ("in", ids)}, preload=["roles", "positions"])
        user_map = {u.id: u for u in users}
        errors: list[str] = []
        for uid in ids:
            user = user_map.get(uid)
            if not user:
                errors.append(f"用户[{uid}]不存在")
                continue
            if user.is_superuser:
                errors.append(f"用户[{uid}]是超级管理员，不能删除")
                continue
            if self.auth.user.id == uid:
                errors.append("不能删除当前登陆用户")
                continue
        if errors:
            raise CustomException(msg="; ".join(errors))

        # 先解除角色/岗位关联，并清空这些用户负责的部门，避免软删除后留下负责人
        await UserCRUD(self.auth, self.db).set_user_roles(user_objs=users, role_objs=[])
        await UserCRUD(self.auth, self.db).set_user_positions(user_objs=users, position_objs=[])
        await self.db.execute(
            update(DeptModel).where(DeptModel.leader_id.in_(ids)).values(leader_id=None)
        )
        await UserCRUD(self.auth, self.db).delete(ids=ids)
        await clear_permission_cache()

    async def _load_users(self, user_ids: list[int], preload: list[str]) -> Sequence[UserModel]:
        """加载用户并校验存在性。"""
        if not user_ids:
            raise CustomException(msg="用户ID列表不能为空")
        users = await UserCRUD(self.auth, self.db).get_list(search={"id": ("in", user_ids)}, preload=preload)
        if len(users) != len(set(user_ids)):
            missing = sorted(set(user_ids) - {u.id for u in users})
            raise CustomException(msg=f"用户不存在: {missing}")
        return users

    async def authorization_snapshot(self, user_id: int) -> AuthSchema:
        """按当前数据库状态重建指定用户的请求身份。

        审批通过后的执行必须使用申请人最新的角色权限和数据范围，不能复用审批人的身份。
        """
        system_auth = AuthSchema(user=CoreUserSchema(id=0, is_superuser=True))
        user = await UserCRUD(system_auth, self.db).get(id=user_id, preload=_USER_CURRENT_PRELOAD)
        if user is None or user.is_deleted:
            raise CustomException(msg="申请人不存在或已删除")
        if user.status != 0:
            raise CustomException(msg="申请人账号已停用")
        permissions, menu_ids = collect_role_permissions(user)
        return AuthSchema(
            user=CoreUserSchema.model_validate(user),
            permissions=permissions,
            menu_ids=menu_ids,
        )

    async def _set_user_roles(self, user_ids: list[int], role_ids: list[int], clear_when_empty: bool = False) -> None:
        """替换用户角色关联：service 校验角色存在性与启用状态，CRUD 仅负责持久化。"""
        if not role_ids:
            if clear_when_empty:
                users = await self._load_users(user_ids, preload=["roles"])
                await UserCRUD(self.auth, self.db).set_user_roles(user_objs=users, role_objs=[])
            return
        users = await self._load_users(user_ids, preload=["roles"])
        roles = await RoleCRUD(self.auth, self.db).get_list(search={"id": ("in", role_ids)})
        missing = set(role_ids) - {r.id for r in roles}
        if missing:
            raise CustomException(msg=f"角色不存在: {sorted(missing)}")
        if any(role.status != 0 for role in roles):
            raise CustomException(msg="部分角色已被禁用")
        await UserCRUD(self.auth, self.db).set_user_roles(user_objs=users, role_objs=roles)

    async def _set_user_positions(self, user_ids: list[int], position_ids: list[int], clear_when_empty: bool = False) -> None:
        """替换用户岗位关联：service 校验岗位存在性与启用状态，CRUD 仅负责持久化。"""
        if not position_ids:
            if clear_when_empty:
                users = await self._load_users(user_ids, preload=["positions"])
                await UserCRUD(self.auth, self.db).set_user_positions(user_objs=users, position_objs=[])
            return
        users = await self._load_users(user_ids, preload=["positions"])
        positions = await PositionCRUD(self.auth, self.db).get_list(search={"id": ("in", position_ids)})
        missing = set(position_ids) - {p.id for p in positions}
        if missing:
            raise CustomException(msg=f"岗位不存在: {sorted(missing)}")
        if any(position.status != 0 for position in positions):
            raise CustomException(msg="部分岗位已被禁用")
        await UserCRUD(self.auth, self.db).set_user_positions(user_objs=users, position_objs=positions)

    async def current_info(self, check_data_scope: bool = True) -> CurrentUserOutSchema:
        user_id = self.auth.user.id
        if not user_id:
            raise CustomException(msg="该数据不存在")

        if not check_data_scope:
            # 轻量模式：只刷新菜单/权限，不加载用户嵌套数据
            menus_raw = await self._load_menus()
            menu_tree = [MenuTreeOutSchema(**item) for item in traversal_to_tree([menu.model_dump(mode="json") for menu in menus_raw])]
            return CurrentUserOutSchema(menus=menu_tree)

        user = await UserCRUD(self.auth, self.db).get(id=user_id, preload=_USER_CURRENT_PRELOAD)
        if user is None:
            raise CustomException(msg="该数据不存在")
        user_dict = CurrentUserOutSchema.model_validate(user)
        if user.dept:
            user_dict.dept_name = user.dept.name
        user_dict.is_superuser = user.is_superuser

        menu_tree = [MenuTreeOutSchema(**item) for item in traversal_to_tree([menu.model_dump(mode="json") for menu in await self._load_menus()])]
        user_dict.menus = menu_tree
        return user_dict

    async def _load_menus(self) -> list[MenuOutSchema]:
        """加载当前用户的菜单列表（不含树形转换）"""
        _pc_only = {"scope": "web"}
        if self.auth.user.is_superuser:
            menu_all = await MenuCRUD(self.auth, self.db).get_list(
                search={"type": ("in", [1, 2, 3, 4]), "status": 0, **_pc_only},
                order_by=[{"order": "asc"}],
            )
            return [MenuOutSchema.model_validate(menu) for menu in menu_all]
        else:
            menu_ids = set(self.auth.menu_ids)
            if not menu_ids:
                return []
            menus = [
                MenuOutSchema.model_validate(menu)
                for menu in await MenuCRUD(self.auth, self.db).get_list(
                    search={"id": ("in", list(menu_ids)), **_pc_only},
                    order_by=[{"order": "asc"}],
                )
            ]
            return self._filter_menus_by_access(menus)

    def _filter_menus_by_access(self, menus: list[MenuOutSchema]) -> list[MenuOutSchema]:
        """按页面访问权限过滤菜单树。

        access_permission 为空表示兼容旧菜单，不做页面级限制；
        有值时要求当前用户拥有该权限，否则该节点及全部后代都不下发。
        目录在所有子节点被过滤后一并移除，避免侧栏出现空目录。
        """
        allowed = set(self.auth.permissions)
        by_id = {menu.id: menu for menu in menus if menu.id is not None}
        by_parent: dict[int | None, list[MenuOutSchema]] = {}
        for menu in menus:
            parent_id = menu.parent_id if menu.parent_id in by_id else None
            by_parent.setdefault(parent_id, []).append(menu)

        def walk(menu: MenuOutSchema) -> list[MenuOutSchema]:
            access = getattr(menu, "access_permission", None)
            if access and access not in allowed:
                return []
            children: list[MenuOutSchema] = []
            for child in by_parent.get(menu.id, []):
                children.extend(walk(child))
            if menu.type == 1 and not children:
                return []
            return [menu, *children]

        result: list[MenuOutSchema] = []
        for root in by_parent.get(None, []):
            result.extend(walk(root))
        return result

    async def update_current_info(self, data: CurrentUserUpdateSchema) -> UserOutSchema:
        user_id = self.auth.user.id
        if not user_id:
            raise CustomException(msg="该数据不存在")

        if data.mobile:
            if exist_mobile := await UserCRUD(self.auth, self.db).get(mobile=data.mobile):
                if exist_mobile.id != user_id:
                    raise CustomException(msg="该数据已存在")
        if data.email:
            if exist_email := await UserCRUD(self.auth, self.db).get(email=data.email):
                if exist_email.id != user_id:
                    raise CustomException(msg="该数据已存在")

        user_update_data = UserUpdateSchema(**data.model_dump())
        await UserCRUD(self.auth, self.db).update(id=user_id, data=user_update_data)
        return await self.detail(id=user_id)

    async def set_available(self, data: BatchSetAvailable) -> None:
        users = await UserCRUD(self.auth, self.db).get_list(search={"id": ("in", data.ids)})
        for user in users:
            if user.is_superuser:
                raise CustomException(msg="超级管理员状态不能修改")
        await UserCRUD(self.auth, self.db).set(ids=data.ids, status=data.status)
        await clear_permission_cache()

    async def change_password(self, data: UserChangePasswordSchema) -> UserOutSchema:
        user_id = self.auth.user.id
        if not user_id:
            raise CustomException(msg="该数据不存在")

        user = await UserCRUD(self.auth, self.db).get_or_404(id=user_id)
        if not await PwdUtil.averify_password(plain_password=data.old_password, password_hash=user.password):
            raise CustomException(msg="原密码输入错误")

        new_password_hash = await PwdUtil.ahash_password(password=data.new_password)
        await UserCRUD(self.auth, self.db).change_password(id=user_id, password_hash=new_password_hash)
        await clear_permission_cache(user_id=user_id)
        return await self.detail(id=user_id)

    async def reset_password(self, data: ResetPasswordSchema) -> UserOutSchema:
        user = await UserCRUD(self.auth, self.db).get_or_404(id=data.id)
        if user.is_superuser:
            raise CustomException(msg="超级管理员密码不能重置")

        new_password_hash = await PwdUtil.ahash_password(password=data.password)
        await UserCRUD(self.auth, self.db).change_password(id=data.id, password_hash=new_password_hash)
        await clear_permission_cache(user_id=data.id)
        return await self.detail(id=data.id)

    async def forget_password(self, data: UserForgetPasswordSchema) -> None:
        """接受忘记密码申请，但不根据用户名直接改密。

        未登录调用方不得设置新密码。管理员请使用 reset_password。
        无论账号是否存在、是否停用、是否超管，均不返回可区分信息（防用户枚举）。
        """
        user = await UserCRUD(self.auth, self.db).get(username=data.username)
        if user is not None and user.status == 0 and not user.is_superuser:
            logger.info("password reset requested for username={}", data.username)
        return None

    async def register(self, data: UserRegisterSchema) -> UserOutSchema:
        """用户注册"""
        exists_user = await UserCRUD(self.auth, self.db).get(username=data.username)
        if exists_user:
            raise CustomException(msg="已存在相同用户名称的账号")

        create_data = UserCreateSchema(
            username=data.username,
            password=await PwdUtil.ahash_password(password=data.password),
            name=data.name or data.username,
            status=0,
        )
        create_data_dict = create_data.model_dump(exclude_none=True, exclude={"role_ids", "position_ids"})
        new_user = await UserCRUD(self.auth, self.db).create(data=create_data_dict)
        if not new_user:
            raise CustomException(msg="注册失败")
        # 注册时 auth 无用户，created_id/updated_id 未设置，补充为自身ID
        await UserCRUD(self.auth, self.db).set([new_user.id], created_id=new_user.id, updated_id=new_user.id)
        logger.info(f"新用户注册成功: {data.username}")
        return await self.detail(id=new_user.id)

    @staticmethod
    def _import_gender(value: Any) -> str:
        """导入模板使用中文性别，落库统一为 0/1/2。"""
        if value is None:
            return "1"
        raw = str(value).strip()
        return {"男": "0", "女": "1", "未知": "2"}.get(raw, raw)

    async def _prefetch_import_caches(self, mapped_rows: list[dict]) -> tuple[dict[int, Any], dict[str, Any]]:
        """批量预取部门和用户，避免导入时逐行查询。"""
        dept_ids: set[int] = set()
        usernames: set[str] = set()
        for row in mapped_rows:
            try:
                dept_ids.add(int(row["dept_id"]))
            except (TypeError, ValueError):
                pass
            raw_username = row.get("username")
            username = str(raw_username).strip() if raw_username is not None else ""
            if username:
                usernames.add(username)

        dept_cache: dict[int, Any] = {}
        if dept_ids:
            depts = await DeptCRUD(self.auth, self.db).get_list(search={"id": ("in", list(dept_ids))})
            dept_cache = {dept.id: dept for dept in depts}
        user_cache: dict[str, Any] = {}
        if usernames:
            users = await UserCRUD(self.auth, self.db).get_list(search={"username": ("in", list(usernames))})
            user_cache = {user.username: user for user in users}
        return dept_cache, user_cache


    async def batch_import(self, file: UploadFile, update_support: bool = False) -> str:
        header_dict = {
            "部门编号": "dept_id",
            "账号": "username",
            "昵称": "name",
            "邮箱": "email",
            "手机号": "mobile",
            "性别": "gender",
            "状态": "status",
        }

        try:
            contents = await file.read()
            await file.close()
            try:
                rows = await ExcelUtil.aread_excel_to_dicts(contents)
            except CustomException:
                raise
            except Exception as exc:
                raise CustomException(msg="导入文件格式错误，请使用下载的模板") from exc

            if not rows:
                raise CustomException(msg="导入文件为空")

            missing_headers = [h for h in header_dict if h not in rows[0]]
            if missing_headers:
                raise CustomException(msg=f"导入文件缺少必要的列: {', '.join(missing_headers)}")

            # 将中文字段名映射为英文字段
            mapped_rows = []
            for row in rows:
                mapped_rows.append({en: row.get(ch) for ch, en in header_dict.items()})

            required_fields = ["username", "name", "dept_id"]
            errors = []
            for field in required_fields:
                missing_count = sum(1 for r in mapped_rows if r.get(field) is None)
                if missing_count:
                    errors.append(f"字段'{field}'有{missing_count}行缺少数据")

            if errors:
                raise CustomException(msg="\n".join(errors))

            if len(mapped_rows) > _USER_IMPORT_MAX_ROWS:
                raise CustomException(msg=f"单次最多导入 {_USER_IMPORT_MAX_ROWS} 行，请分批导入")

            success_count = 0
            error_msgs = []
            try:
                dept_cache, user_cache = await self._prefetch_import_caches(mapped_rows)
            except Exception as exc:
                logger.warning(f"批量导入预取部门/用户失败，回退为逐行查询: {exc!s}")
                dept_cache, user_cache = None, None

            for i, row in enumerate(mapped_rows, start=2):
                if dept_cache is None and user_cache is None:
                    count_delta, err = await self._process_import_row(i, row, update_support)
                else:
                    count_delta, err = await self._process_import_row(
                        i,
                        row,
                        update_support,
                        dept_cache=dept_cache,
                        user_cache=user_cache,
                    )
                if err:
                    error_msgs.append(err)
                else:
                    success_count += count_delta

            result = f"成功导入 {success_count} 条数据"
            if error_msgs:
                result += "\n错误信息:\n" + "\n".join(error_msgs)
            return result

        except CustomException:
            # 业务异常原样透传（导入文件为空 / 缺少必要列 / 单行数据不合法等属客户端可修正，保留 400）
            raise
        except Exception as e:
            logger.error(f"批量导入用户失败: {e!s}")
            raise

    async def _process_import_row(
        self,
        row_num: int,
        row: dict,
        update_support: bool,
        *,
        dept_cache: dict[int, Any] | None = None,
        user_cache: dict[str, Any] | None = None,
    ) -> tuple[int, str | None]:
        """处理单行导入数据

        验证字段合法性，执行创建或更新操作。

        参数:
        - row_num (int): Excel 行号（用于错误提示）
        - row (dict): 经过字段映射后的用户数据行
        - update_support (bool): 是否支持更新已存在用户
        - dept_cache: 批量预取的部门缓存；None 表示逐行查询
        - user_cache: 批量预取的用户缓存；None 表示逐行查询

        返回:
        - tuple[int, str | None]: (成功计数增量, 错误信息或 None)
        """
        try:
            username = (str(row["username"]) if row["username"] is not None else "").strip()
            name = (str(row["name"]) if row["name"] is not None else "").strip()
            if not username:
                return 0, f"第{row_num}行: 账号不能为空"
            if not name:
                return 0, f"第{row_num}行: 昵称不能为空"

            dept_id = int(row["dept_id"])
            dept = dept_cache.get(dept_id) if dept_cache is not None else await DeptCRUD(self.auth, self.db).get(id=dept_id)
            if not dept:
                return 0, f"第{row_num}行: 部门ID {dept_id} 不存在"

            user_data = {
                "username": username,
                "name": name,
                "email": str(row["email"]).strip() if row.get("email") is not None else None,
                "mobile": str(row["mobile"]).strip() if row.get("mobile") is not None else None,
                "gender": self._import_gender(row.get("gender")),
                "status": 0 if str(row["status"]).strip() == "正常" else 1,
                "dept_id": dept_id,
            }

            if user_cache is not None:
                exists_user = user_cache.get(username)
            else:
                exists_user = await UserCRUD(self.auth, self.db).get(username=username)
            if exists_user:
                if exists_user.is_superuser:
                    return 0, f"第{row_num}行: 超级管理员不允许修改"
                if update_support:
                    user_update_data = UserUpdateSchema(**user_data)
                    await UserCRUD(self.auth, self.db).update(id=exists_user.id, data=user_update_data)
                    return 1, None
                else:
                    return 0, f"第{row_num}行: 用户 {user_data['username']} 已存在"
            else:
                user_create_data = {
                    **user_data,
                    "password": await PwdUtil.ahash_password(password=settings.PASSWORD_IMPORT_DEFAULT),
                }
                user_create_schema = UserCreateSchema(**user_create_data)
                new_user = await UserCRUD(self.auth, self.db).create(
                    data=user_create_schema.model_dump(exclude_none=True, exclude={"role_ids", "position_ids"})  # type: ignore[arg-type]
                )
                if user_cache is not None:
                    user_cache[username] = new_user
                await self._set_user_roles(user_ids=[new_user.id], role_ids=user_create_schema.role_ids or [])
                await self._set_user_positions(user_ids=[new_user.id], position_ids=user_create_schema.position_ids or [])
                return 1, None

        except Exception as e:
            return 0, f"第{row_num}行: 异常{e!s}"

    @staticmethod
    def get_import_template() -> bytes:
        header_list = [
            "部门编号",
            "账号",
            "昵称",
            "邮箱",
            "手机号",
            "性别",
            "状态",
        ]
        selector_header_list = ["性别", "状态"]
        option_list = [
            {"性别": ["男", "女", "未知"]},
            {"状态": ["正常", "停用"]},
        ]
        return ExcelUtil.get_excel_template(
            header_list=header_list,
            selector_header_list=selector_header_list,
            option_list=option_list,
        )

    @staticmethod
    def _export_gender(value: Any) -> str:
        """导出模板使用中文性别，与库内 0/1/2 编码保持一致。"""
        return {"0": "男", "1": "女", "2": "未知"}.get(str(value) if value is not None else "", "未知")

    @staticmethod
    async def export_list(user_list: list[dict[str, Any]]) -> bytes:
        if not user_list:
            raise CustomException(msg="没有数据可导出")

        mapping_dict = {
            "id": "用户编号",
            "avatar": "头像",
            "username": "用户名称",
            "name": "用户昵称",
            "dept_name": "部门",
            "email": "邮箱",
            "mobile": "手机号",
            "gender": "性别",
            "status": "状态",
            "is_superuser": "是否超级管理员",
            "last_login": "最后登录时间",
            "description": "备注",
            "created_time": "创建时间",
            "updated_time": "更新时间",
            "updated_id": "更新者ID",
        }

        data = user_list.copy()
        for item in data:
            item["status"] = "启用" if item.get("status") == 0 else "停用"
            item["gender"] = UserService._export_gender(item.get("gender"))
            item["is_superuser"] = "是" if item.get("is_superuser") else "否"
            item["creator"] = item.get("created_by", {}).get("name", "未知") if isinstance(item.get("created_by"), dict) else "未知"

        return await ExcelUtil.aexport_list2excel(list_data=data, mapping_dict=mapping_dict)
