"""FastapiAdmin 应用工厂：唯一的应用构建与生命周期定义点。"""

import asyncio
from collections.abc import AsyncGenerator
from typing import Any

from fastapi import FastAPI
from fastapi.concurrency import asynccontextmanager
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from .config import path_conf
from .config.setting import settings
from .core.exceptions import handle_exception
from .core.logger import logger
from .core.telemetry import build_fastapi_telemetry
from .utils.common_util import import_module
from .utils.console import console_end, console_start


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[Any, Any]:
    from app.core.database import async_engine
    from app.core.dbos import start_dbos_async, stop_dbos
    from app.core.permission_cache import bind_permission_cache_redis, clear_permission_cache
    from app.core.redis_crud import redis_connect
    from app.core.security import validate_jwt_configuration
    from app.modules.ai.chat.crud import init_agno_tables
    from app.modules.ai.chat.tracing import setup_agno_tracing
    from app.modules.system.dict.service import DictDataService
    from app.modules.system.params.service import ParamsService
    from app.scripts.initialize import InitializeData

    validate_jwt_configuration()
    await InitializeData().init_db()
    logger.info(f"✅ {settings.DATABASE_TYPE} 连接初始化完成")
    await init_agno_tables()
    logger.info("✅ AI 会话表 初始化完成")
    setup_agno_tracing()
    await redis_connect(app, status=True)
    bind_permission_cache_redis(app.state.redis)
    # 迁移可能改变菜单/按钮权限，启动时清一次权限缓存，避免用户继续使用旧快照
    await clear_permission_cache()
    logger.info("✅ Redis 连接初始化完成")
    await ParamsService.init_cache(redis=app.state.redis)
    logger.info("✅ Redis系统参数 初始化完成")
    await DictDataService.init_cache(redis=app.state.redis)
    logger.info("✅ Redis数据字典 初始化完成")
    # 必须在当前事件循环内 launch，DBOS 才会把队列 workflow 提交到 FastAPI 的循环；
    # 若放进 to_thread，异步 workflow 在 DBOS 自带的后台 loop 运行，会和请求共用
    # 同一个 asyncpg 连接池并触发 “Future attached to a different loop”。
    await start_dbos_async()
    from app.modules.task.cronjob.node.dbos_schedules import sync_all_node_schedules

    synced = await sync_all_node_schedules()
    logger.info(f"✅ DBOS 定时调度 初始化完成（{synced} 个节点）")
    from app.modules.ai.management.worker import set_main_loop, set_main_redis

    set_main_loop(asyncio.get_running_loop())
    set_main_redis(app.state.redis)

    console_start(
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        reload=settings.DEBUG,
        database_type=settings.DATABASE_TYPE,
        database_ready=True,
        redis_ready=True,
        scheduler_ready=True,
    )

    yield

    try:
        stop_dbos()
        await redis_connect(app, status=False)
        logger.info("✅ redis 连接已关闭")
        await async_engine.dispose()
        logger.info(f"✅ {settings.DATABASE_TYPE} 连接已关闭")
    except Exception as e:
        logger.error("❌ 应用关闭过程中发生错误: {}", e)
        raise SystemExit(1)
    finally:
        console_end()


def register_middlewares(app: FastAPI) -> None:
    for middleware in settings.MIDDLEWARE_LIST[::-1]:
        if not middleware:
            continue
        middleware = import_module(middleware, desc="中间件")
        app.add_middleware(middleware)


def register_exceptions(app: FastAPI) -> None:
    handle_exception(app)


def register_routers(app: FastAPI) -> None:
    from app.api.v1.routers import api_v1
    app.include_router(api_v1)

    from app.core.discover import dynamic_router
    dynamic_router.init_app(app)


def register_static(app: FastAPI) -> None:
    """注册静态文件路由。"""
    path_conf.STATIC_DIR.mkdir(parents=True, exist_ok=True)
    app.mount(path=settings.STATIC_URL, app=StaticFiles(directory=path_conf.STATIC_DIR), name=path_conf.STATIC_DIR.name)


def register_docs(app: FastAPI) -> None:
    """注册文档路由。"""
    swagger_ui_redirect_url = str(app.swagger_ui_oauth2_redirect_url)
    # 文档页可能被代理挂在 /api/v1 下，也可能本地直接从 /docs 访问。
    # 用相对地址让浏览器按当前页面 URL 解析，避免写死根路径。
    openapi_doc_url = str(app.openapi_url).lstrip("/")

    @app.get(swagger_ui_redirect_url, include_in_schema=False)
    async def swagger_ui_redirect():
        return get_swagger_ui_oauth2_redirect_html()

    @app.get(settings.DOCS_URL, include_in_schema=False)
    async def custom_swagger_ui_html() -> HTMLResponse:
        return get_swagger_ui_html(
            openapi_url=openapi_doc_url,
            title=app.title + " - Swagger UI",
            oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
            swagger_js_url=settings.SWAGGER_JS_URL,
            swagger_css_url=settings.SWAGGER_CSS_URL,
            swagger_favicon_url=settings.FAVICON_URL,
        )

    @app.get(settings.REDOC_URL, include_in_schema=False)
    async def custom_redoc_html() -> HTMLResponse:
        return get_redoc_html(
            openapi_url=openapi_doc_url,
            title=app.title + " - ReDoc",
            redoc_js_url=settings.REDOC_JS_URL,
            redoc_favicon_url=settings.FAVICON_URL,
        )


def register_frontend(app: FastAPI) -> None:
    """注册前端静态文件路由。"""
    if path_conf.FRONTEND_DIST_DIR.exists():
        # 如果你的前端文件是稍后创建的（例如在创建应用对象之后通过单独的构建步骤生成），请设置 check_dir=False
        app.frontend("/", directory=str(path_conf.FRONTEND_DIST_DIR), check_dir="auto")


def create_app() -> FastAPI:
    """创建 FastAPI 应用实例并完成日志、中间件、路由与静态资源注册。

    返回:
    - FastAPI: 已配置生命周期的应用对象。
    """

    # 创建FastAPI应用
    app = FastAPI(
        **settings.FASTAPI_CONFIG,
        lifespan=lifespan,
        telemetry=build_fastapi_telemetry(),
    )
    # 注册异常处理器
    register_exceptions(app)
    # 注册中间件
    register_middlewares(app)
    # 注册路由
    register_routers(app)
    # 注册静态文件
    register_static(app)
    # 注册API文档（豁免限流）
    register_docs(app)
    # 注册前端
    register_frontend(app)
    return app
