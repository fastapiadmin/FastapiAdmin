import json
from typing import Any

from redis.asyncio.client import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.enums import RedisInitKeyConfig
from app.core.base_schema import AuthSchema, BatchSetAvailable, PageResultSchema
from app.core.column_permission import apply_column_mask, load_allowed_columns
from app.core.database import async_db_session
from app.core.exceptions import CustomException
from app.core.logger import logger
from app.core.redis_crud import RedisCURD
from app.utils.common_util import format_bound_names, search_to_dict

from .crud import DictDataCRUD, DictTypeCRUD
from .schema import (
    DictDataCreateSchema,
    DictDataOutSchema,
    DictDataQueryParam,
    DictDataUpdateSchema,
    DictTypeCreateSchema,
    DictTypeOutSchema,
    DictTypeQueryParam,
    DictTypeUpdateSchema,
)

_DICT_TYPE_COLUMN_FIELDS: dict[str, tuple[str, ...]] = {
    "dict_name": ("dict_name",),
    "dict_type": ("dict_type",),
    "status": ("status",),
}


class DictTypeService:
    """字典类型管理服务

    设计：实例方法承载「当前用户上下文 (auth)」，``redis`` 仍是方法参数
    （因为不是每个端点都用到）。调用方写法由 ``XxxService.method_service(auth=...)``
    改为 ``XxxService(auth).method(...)``。
    """

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def detail(self, id: int) -> DictTypeOutSchema:
        """获取数据字典类型详情

        参数:
        - id (int): 数据字典类型ID

        返回:
        - DictTypeOutSchema: 字典类型响应模型
        """
        obj = await DictTypeCRUD(self.auth, self.db).get_or_404(id=id)
        result = DictTypeOutSchema.model_validate(obj)
        apply_column_mask(result, await load_allowed_columns(self.db, getattr(self.auth, "user", None), "/system/dict"), _DICT_TYPE_COLUMN_FIELDS)
        return result

    async def get_list(
        self,
        search: DictTypeQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> list[DictTypeOutSchema]:
        """获取数据字典类型列表

        参数:
        - search (DictTypeQueryParam | None): 搜索条件模型
        - order_by (list[dict] | None): 排序字段列表

        返回:
        - list[DictTypeOutSchema]: 字典类型响应模型列表
        """
        obj_list = await DictTypeCRUD(self.auth, self.db).get_list(search=search_to_dict(search), order_by=order_by)
        allowed = await load_allowed_columns(self.db, getattr(self.auth, "user", None), "/system/dict")
        result = [DictTypeOutSchema.model_validate(obj) for obj in obj_list]
        for item in result:
            apply_column_mask(item, allowed, _DICT_TYPE_COLUMN_FIELDS)
        return result

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: DictTypeQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> PageResultSchema[DictTypeOutSchema]:
        """分页查询字典类型（数据库 OFFSET/LIMIT）。

        参数:
        - page_no (int): 页码（从 1 开始）
        - page_size (int): 每页条数
        - search (DictTypeQueryParam | None): 查询条件
        - order_by (list[dict] | None): 排序字段列表

        返回:
        - PageResultSchema[DictTypeOutSchema]: 分页结果
        """
        offset = (page_no - 1) * page_size
        page_result = await DictTypeCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=order_by or [{"id": "asc"}],
            search=search_to_dict(search),
            out_schema=DictTypeOutSchema,
        )
        if not hasattr(page_result, "items"):
            return page_result
        allowed = await load_allowed_columns(self.db, getattr(self.auth, "user", None), "/system/dict")
        for item in page_result.items:
            apply_column_mask(item, allowed, _DICT_TYPE_COLUMN_FIELDS)
        return page_result

    async def create(self, redis: Redis, data: DictTypeCreateSchema) -> DictTypeOutSchema:
        """创建数据字典类型

        参数:
        - redis (Redis): Redis客户端
        - data (DictTypeCreateSchema): 数据字典类型创建模型

        返回:
        - DictTypeOutSchema: 字典类型响应模型
        """
        crud = DictTypeCRUD(self.auth, self.db)

        # 软删除保留 dict_type 唯一键：同类型时恢复旧记录，避免重建撞唯一索引。
        deleted = await crud.get(dict_type=data.dict_type, include_deleted=True)
        if deleted:
            if not getattr(deleted, "is_deleted", False):
                raise CustomException(msg="创建失败，字典编码已存在")
            active_name = await crud.get(dict_name=data.dict_name)
            if active_name and active_name.id != deleted.id:
                raise CustomException(msg="创建失败，该数据已存在")
            obj = await crud.restore(
                id=deleted.id, data=data.model_dump(exclude_none=True)
            )
        else:
            exist_obj = await crud.get(dict_name=data.dict_name)
            if exist_obj:
                raise CustomException(msg="创建失败，该数据已存在")
            exist_code = await crud.get(dict_type=data.dict_type)
            if exist_code:
                raise CustomException(msg="创建失败，字典编码已存在")
            obj = await crud.create(data=data)

        new_obj_dict = DictTypeOutSchema.model_validate(obj)

        redis_key = f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{data.dict_type}"

        try:
            await RedisCURD(redis).set(
                key=redis_key,
                value="[]",
                expire=None,
            )
            logger.info(f"创建字典类型成功: {new_obj_dict}")
        except Exception as e:
            logger.error(f"创建字典类型失败: {e}")
            raise

        return new_obj_dict

    async def update(
        self,
        redis: Redis,
        id: int,
        data: DictTypeUpdateSchema,
    ) -> DictTypeOutSchema:
        """更新数据字典类型

        参数:
        - redis (Redis): Redis客户端
        - id (int): 数据字典类型ID
        - data (DictTypeUpdateSchema): 数据字典类型更新模型

        返回:
        - DictTypeOutSchema: 字典类型响应模型
        """
        exist_obj = await DictTypeCRUD(self.auth, self.db).get_or_404(id=id, msg="更新失败，该数据不存在")
        if exist_obj.dict_name != data.dict_name:
            raise CustomException(msg="更新失败，数据字典类型名称不可以修改")

        # 如果字典类型修改或状态变更，则修改对应字典数据的类型和状态
        if exist_obj.dict_type != data.dict_type or exist_obj.status != data.status:
            # 级联批量更新关联字典数据：先取类型下未删除的数据行，再走 CRUDBase.set
            # （get_list/set 自动带软删过滤 + 数据权限，不再直改软删记录）
            data_crud = DictDataCRUD(self.auth, self.db)
            rows = await data_crud.get_list(search={"dict_type": exist_obj.dict_type})
            if rows:
                update_values: dict[str, Any] = {"status": data.status}
                if exist_obj.dict_type != data.dict_type:
                    update_values["dict_type"] = data.dict_type
                await data_crud.set(ids=[row.id for row in rows], **update_values)

        obj = await DictTypeCRUD(self.auth, self.db).update(id=id, data=data)
        if exist_obj.dict_type != data.dict_type:
            await RedisCURD(redis).delete(f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{exist_obj.dict_type}")

        new_obj_dict = DictTypeOutSchema.model_validate(obj)

        redis_key = f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{data.dict_type}"
        try:
            # 获取当前字典类型的所有字典数据，确保包含最新状态
            dict_data_list = await DictDataCRUD(self.auth, self.db).get_list(search={"dict_type": data.dict_type})
            dict_data = [DictDataOutSchema.model_validate(row).model_dump(mode="json") for row in dict_data_list if row]

            value = json.dumps(dict_data, ensure_ascii=False)
            await RedisCURD(redis).set(
                key=redis_key,
                value=value,
                expire=None,
            )
            logger.info(f"更新字典类型成功并刷新缓存: {new_obj_dict}")
        except Exception as e:
            logger.error(f"更新字典类型缓存失败: {e}")
            raise

        return new_obj_dict

    async def delete(self, redis: Redis, ids: list[int]) -> None:
        """删除数据字典类型

        参数:
        - redis (Redis): Redis客户端
        - ids (list[int]): 数据字典类型ID列表

        返回:
        - None
        """
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        existing = await DictTypeCRUD(self.auth, self.db).get_list(search={"id": ("in", ids)})
        existing_map = {obj.id: obj for obj in existing}
        # 收集所有 dict_type 及具体字典数据，删除失败时精确提示
        dict_types = {obj.dict_type for obj in existing if obj.id in ids}
        dict_data_labels: dict[str, list[str]] = {}
        rows = (
            await DictDataCRUD(self.auth, self.db).get_list(search={"dict_type": ("in", sorted(dict_types))})
            if dict_types
            else []
        )
        for row in rows:
            dt = getattr(row, "dict_type", None)
            if dt:
                dict_data_labels.setdefault(dt, []).append(
                    getattr(row, "dict_label", None)
                    or getattr(row, "dict_value", None)
                    or str(getattr(row, "id", ""))
                )

        messages: list[str] = []
        for nid in ids:
            if nid not in existing_map:
                raise CustomException(msg="删除失败，该数据不存在")
            exist_obj = existing_map[nid]
            labels = dict_data_labels.get(exist_obj.dict_type)
            if labels:
                messages.append(
                    f"字典类型「{getattr(exist_obj, 'dict_name', exist_obj.dict_type)}」下存在字典数据：{format_bound_names(labels)}"
                )
        if messages:
            raise CustomException(msg="；".join(messages) + "，请先删除字典数据")
        # 验证通过后统一删除 Redis 缓存
        existing_dict_types = {obj.dict_type for obj in existing if obj.id in ids}
        redis_keys = [f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{dt}" for dt in sorted(existing_dict_types)]
        if redis_keys:
            try:
                await RedisCURD(redis).delete(*redis_keys)
                logger.info(f"删除字典类型缓存: {', '.join(sorted(existing_dict_types))}")
            except Exception as e:
                logger.error(f"删除字典类型缓存失败: {e}")
                raise
        await DictTypeCRUD(self.auth, self.db).delete(ids=ids)

    async def set_available(self, data: BatchSetAvailable, redis: Redis | None = None) -> None:
        """设置数据字典类型状态，并同步受影响类型的缓存。"""
        await DictTypeCRUD(self.auth, self.db).set(ids=data.ids, status=data.status)
        if redis is None:
            return
        types = await DictTypeCRUD(self.auth, self.db).get_list(search={"id": ("in", data.ids)})
        dict_types = sorted({item.dict_type for item in types if getattr(item, "dict_type", None)})
        if not dict_types:
            return
        if data.status == 0:
            await DictDataService(self.auth, self.db)._refresh_dict_caches(redis, dict_types)
        else:
            keys = [f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{dt}" for dt in dict_types]
            await RedisCURD(redis).delete(*keys)

class DictDataService:
    """字典数据管理服务

    设计同 DictTypeService：实例方法 + ``__init__(auth)``。
    """

    def __init__(self, auth: AuthSchema, db: AsyncSession) -> None:
        self.auth = auth
        self.db = db

    async def detail(self, id: int) -> DictDataOutSchema:
        """获取数据字典数据详情

        参数:
        - id (int): 数据字典数据ID

        返回:
        - DictDataOutSchema: 字典数据响应模型
        """
        obj = await DictDataCRUD(self.auth, self.db).get_or_404(id=id)
        return DictDataOutSchema.model_validate(obj)

    async def get_list(
        self,
        search: DictDataQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> list[DictDataOutSchema]:
        """获取数据字典数据列表

        参数:
        - search (DictDataQueryParam | None): 搜索条件模型
        - order_by (list[dict] | None): 排序字段列表

        返回:
        - list[DictDataOutSchema]: 字典数据响应模型列表
        """
        obj_list = await DictDataCRUD(self.auth, self.db).get_list(search=search_to_dict(search), order_by=order_by)
        return [DictDataOutSchema.model_validate(obj) for obj in obj_list]

    async def page(
        self,
        page_no: int,
        page_size: int,
        search: DictDataQueryParam | None = None,
        order_by: list[dict] | None = None,
    ) -> PageResultSchema[DictDataOutSchema]:
        """分页查询字典数据（数据库 OFFSET/LIMIT）。

        参数:
        - page_no (int): 页码（从 1 开始）
        - page_size (int): 每页条数
        - search (DictDataQueryParam | None): 查询条件
        - order_by (list[dict] | None): 排序字段列表

        返回:
        - PageResultSchema[DictDataOutSchema]: 分页结果
        """
        offset = (page_no - 1) * page_size
        return await DictDataCRUD(self.auth, self.db).page(
            offset=offset,
            limit=page_size,
            order_by=order_by or [{"id": "asc"}],
            search=search_to_dict(search),
            out_schema=DictDataOutSchema,
        )

    @staticmethod
    async def init_cache(redis: Redis) -> None:
        """应用初始化: 获取所有字典类型对应的字典数据信息并按租户缓存（无 auth）。

        参数:
        - redis (Redis): Redis客户端

        返回:
        - None
        """
        try:
            async with async_db_session() as session, session.begin():
                init_auth = AuthSchema()
                all_types = await DictTypeCRUD(init_auth, session).get_list()
                obj_list = [item for item in all_types if getattr(item, "status", 0) == 0]
                if not obj_list:
                    logger.warning("未找到任何字典类型数据")
                    return

                grouped_rows: dict[str, list] = {}
                all_rows = await DictDataCRUD(init_auth, session).get_list()
                for row in all_rows:
                    if not row or getattr(row, "status", 0) != 0:
                        continue
                    dict_type = getattr(row, "dict_type", None)
                    if dict_type:
                        grouped_rows.setdefault(dict_type, []).append(row)

                for obj in obj_list:
                    dict_type = obj.dict_type
                    try:
                        dict_data = [
                            DictDataOutSchema.model_validate(row).model_dump(mode="json")
                            for row in grouped_rows.get(dict_type, [])
                        ]
                        redis_key = f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{dict_type}"
                        value = json.dumps(dict_data, ensure_ascii=False)
                        await RedisCURD(redis).set(
                            key=redis_key,
                            value=value,
                            expire=None,
                        )
                    except Exception as e:
                        logger.error(f"❌ 初始化字典数据失败 [{dict_type}]: {e}")

        except Exception as e:
            logger.error(f"❌️ 字典初始化过程发生错误: {e}")
            raise

    @staticmethod
    async def get_init_cache(redis: Redis, dict_type: str) -> list[dict]:
        """从缓存获取字典数据列表信息（无 auth）。

        参数:
        - redis (Redis): Redis客户端
        - dict_type (str): 字典类型

        返回:
        - list[dict]: 字典数据列表
        """

        def _parse(data: str | list | None) -> list[dict] | None:
            """尝试反序列化 Redis 返回的字典缓存数据"""
            if data is None:
                return None
            if isinstance(data, list):
                return data
            try:
                return json.loads(data)
            except (json.JSONDecodeError, TypeError):
                return None

        try:
            redis_key = f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{dict_type}"
            obj_list_dict = await RedisCURD(redis).get(redis_key)

            result = _parse(obj_list_dict)
            if result is not None:
                return result

            # 缓存未命中时只回源当前 dict_type，禁止一次 miss 重建全部类型
            logger.warning(f"字典缓存未命中或格式异常，按类型回源: {dict_type}")
            async with async_db_session() as session, session.begin():
                init_auth = AuthSchema()
                dict_type_obj = await DictTypeCRUD(init_auth, session).get(dict_type=dict_type)
                if not dict_type_obj:
                    raise CustomException(msg="该数据不存在")
                if dict_type_obj.status != 0:
                    await RedisCURD(redis).set(key=redis_key, value="[]", expire=60)
                    return []
                rows = await DictDataCRUD(init_auth, session).get_list(search={"dict_type": dict_type})
                data = [
                    DictDataOutSchema.model_validate(row).model_dump(mode="json")
                    for row in rows
                    if row and getattr(row, "status", 0) == 0
                ]
            await RedisCURD(redis).set(key=redis_key, value=json.dumps(data, ensure_ascii=False))
            return data
        except CustomException:
            raise
        except Exception as e:
            logger.error(f"获取字典缓存失败: {e!s}")
            raise

    async def _refresh_dict_cache(self, redis: Redis, dict_type: str) -> None:
        """刷新指定字典类型的 Redis 缓存

        从数据库拉取全量数据，序列化后写入 Redis。

        参数:
        - redis (Redis): Redis 客户端
        - dict_type (str): 字典类型
        """
        await self._refresh_dict_caches(redis, [dict_type])

    async def _refresh_dict_caches(self, redis: Redis, dict_types: list[str] | set[str]) -> None:
        """批量刷新多个字典类型的 Redis 缓存。

        参数:
        - redis (Redis): Redis 客户端
        - dict_types: 需要刷新的字典类型集合。
        """
        types = sorted({dict_type for dict_type in dict_types if dict_type})
        if not types:
            return
        dict_data_list = await DictDataCRUD(self.auth, self.db).get_list(
            search={"dict_type": ("in", types)}
        )
        grouped: dict[str, list] = {}
        for row in dict_data_list:
            if row and getattr(row, "status", 0) == 0:
                dict_type = getattr(row, "dict_type", None)
                if dict_type in types:
                    grouped.setdefault(dict_type, []).append(row)
        for dict_type in types:
            dict_data = [
                DictDataOutSchema.model_validate(row).model_dump(mode="json")
                for row in grouped.get(dict_type, [])
            ]
            redis_key = f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{dict_type}"
            value = json.dumps(dict_data, ensure_ascii=False)
            await RedisCURD(redis).set(key=redis_key, value=value, expire=None)

    async def create(self, redis: Redis, data: DictDataCreateSchema) -> DictDataOutSchema:
        """创建数据字典数据

        参数:
        - redis (Redis): Redis客户端
        - data (DictDataCreateSchema): 数据字典数据创建模型

        返回:
        - DictDataOutSchema: 字典数据响应模型
        """
        # 检查相同字典类型下dict_label是否已存在
        exist_label_obj = await DictDataCRUD(self.auth, self.db).get(dict_type=data.dict_type, dict_label=data.dict_label)
        if exist_label_obj:
            raise CustomException(msg=f'创建失败，该字典类型下的字典标签"{data.dict_label}"已存在')

        # 检查相同字典类型下dict_value是否已存在
        exist_value_obj = await DictDataCRUD(self.auth, self.db).get(dict_type=data.dict_type, dict_value=data.dict_value)
        if exist_value_obj:
            raise CustomException(msg=f'创建失败，该字典类型下的字典键值"{data.dict_value}"已存在')

        obj = await DictDataCRUD(self.auth, self.db).create(data=data)

        try:
            await self._refresh_dict_cache(redis, data.dict_type)
            logger.info(f"创建字典数据写入缓存成功: {obj}")
        except Exception as e:
            logger.error(f"创建字典数据写入缓存失败: {e}")
            raise

        return DictDataOutSchema.model_validate(obj)

    async def update(
        self,
        redis: Redis,
        id: int,
        data: DictDataUpdateSchema,
    ) -> DictDataOutSchema:
        """更新数据字典数据

        参数:
        - redis (Redis): Redis客户端
        - id (int): 数据字典数据ID
        - data (DictDataUpdateSchema): 数据字典数据更新模型

        返回:
        - DictDataOutSchema: 字典数据响应模型
        """
        exist_obj = await DictDataCRUD(self.auth, self.db).get_or_404(id=id, msg="更新失败，该数据不存在")

        # 检查相同字典类型下dict_label是否已存在（排除当前记录）
        if exist_obj.dict_label != data.dict_label:
            exist_label_obj = await DictDataCRUD(self.auth, self.db).get(dict_type=data.dict_type, dict_label=data.dict_label)
            if exist_label_obj:
                raise CustomException(msg=f'更新失败，该字典类型下的字典标签"{data.dict_label}"已存在')

        # 检查相同字典类型下dict_value是否已存在（排除当前记录）
        if exist_obj.dict_value != data.dict_value:
            exist_value_obj = await DictDataCRUD(self.auth, self.db).get(dict_type=data.dict_type, dict_value=data.dict_value)
            if exist_value_obj:
                raise CustomException(msg=f'更新失败，该字典类型下的字典键值"{data.dict_value}"已存在')

        old_type = exist_obj.dict_type
        obj = await DictDataCRUD(self.auth, self.db).update(id=id, data=data)

        # DB 更新后再刷新；类型变更时旧类型也必须刷掉已移走的数据
        old_key = f"{RedisInitKeyConfig.SYSTEM_DICT.key}:1:{old_type}"
        try:
            if old_type != data.dict_type:
                await RedisCURD(redis).delete(old_key)
            await self._refresh_dict_cache(redis, data.dict_type)
            logger.info(f"更新字典数据写入缓存成功: {obj}")
        except Exception as e:
            logger.error(f"更新字典数据写入缓存失败: {e}")
            raise

        return DictDataOutSchema.model_validate(obj)

    async def delete(self, redis: Redis, ids: list[int]) -> None:
        """删除数据字典数据

        参数:
        - redis (Redis): Redis客户端
        - ids (list[int]): 数据字典数据ID列表

        返回:
        - None
        """
        if not ids:
            raise CustomException(msg="删除失败，删除对象不能为空")
        existing = await DictDataCRUD(self.auth, self.db).get_list(search={"id": ("in", ids)})
        existing_map = {obj.id: obj for obj in existing}
        for nid in ids:
            if nid not in existing_map:
                raise CustomException(msg="删除失败，该数据不存在")
        # 按 dict_type 分组，每组的缓存只刷新一次
        type_groups: dict[str, list[int]] = {}
        for obj in existing:
            if obj.id in ids:
                type_groups.setdefault(obj.dict_type, []).append(obj.id)
        await DictDataCRUD(self.auth, self.db).delete(ids=ids)
        if type_groups:
            try:
                await self._refresh_dict_caches(redis, list(type_groups))
                logger.info(f"删除字典数据并刷新缓存: dict_types={','.join(sorted(type_groups))}")
            except Exception as e:
                logger.error(f"删除字典数据刷新缓存失败: {e}")
                raise

    async def set_available(self, data: BatchSetAvailable, redis: Redis | None = None) -> None:
        """设置数据字典数据状态，并刷新受影响的字典类型缓存。"""
        await DictDataCRUD(self.auth, self.db).set(ids=data.ids, status=data.status)
        if redis is None:
            return
        rows = await DictDataCRUD(self.auth, self.db).get_list(search={"id": ("in", data.ids)})
        await self._refresh_dict_caches(redis, {row.dict_type for row in rows})
