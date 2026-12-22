import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.common.enums import EnvironmentEnum
from app.config.db_url import build_redis_url, build_sqlalchemy_url
from app.config.path_conf import ENV_DIR


class Settings(BaseSettings):
    """系统配置类"""

    model_config = SettingsConfigDict(
        env_file=ENV_DIR / f".env.{os.getenv('ENVIRONMENT')}",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=True,  # 区分大小写
    )

    # ================================================= #
    # ******************* 项目环境 ****************** #
    # ================================================= #
    ENVIRONMENT: EnvironmentEnum = EnvironmentEnum.DEV

    # ================================================= #
    # ******************* 服务器配置 ****************** #
    # ================================================= #
    SERVER_HOST: str = "0.0.0.0"  # 允许访问的IP地址
    SERVER_PORT: int = 8001  # 服务端口
    WORKERS: int = 1  # uvicorn worker 进程数（prod 环境可调大；>1 时确保 Redis 共享 jobstore 不重复调度）
    TRUSTED_PROXY_HOPS: int = 1  # 前置可信反向代理跳数（docker 部署默认单层 nginx；直连公网部署填 0）
    HTTPS_REDIRECT_ENABLED: bool = True  # prod 是否强制 HTTP→HTTPS（内网/自建反代可关闭）
    TRUSTED_HOST_ENABLED: bool = True  # prod 是否启用 Host 白名单（内网/自建反代可关闭）
    OUTBOUND_HTTP_ALLOWED_HOSTS: list[str] = []  # 出站 HTTP 允许访问内网/回环的主机名/IP/CIDR；本地 Ollama 等场景显式配置

    # ================================================= #
    # ******************* API文档配置 ****************** #
    # ================================================= #
    DEBUG: bool = True  # 调试模式
    TITLE: str = "🎉 FastapiAdmin 🎉 "  # 文档标题
    VERSION: str = "3.5.0"  # 版本号
    DESCRIPTION: str = "一个基于fastapi、sqlalchemy、redis实现的轻量化框架"  # 文档描述
    SUMMARY: str = "接口汇总"  # 文档概述
    DOCS_URL: str = "/docs"  # Swagger UI路径
    REDOC_URL: str = "/redoc"  # ReDoc路径
    WEB_URL: str = "/web"  # 前端路径
    ROOT_PATH: str = "/api/v1"  # API路由前缀

    # ================================================= #
    # ******************** 日志配置 ******************** #
    # ================================================= #
    LOGGER_LEVEL: str = "DEBUG"  # 日志级别

    # ================================================= #
    # ******************** 跨域配置 ******************** #
    # ================================================= #
    PROD_CORS_ORIGINS: str = ""  # 生产环境允许的域名列表，逗号分隔，如 "https://admin.example.com,https://www.example.com"；生产留空=拒绝全部跨域请求
    CORS_STRICT_STARTUP: bool = False  # True 时「生产未配置 PROD_CORS_ORIGINS」直接启动失败（默认只告警，保持向后兼容）
    ALLOW_METHODS: list[str] = ["*"]  # 允许的HTTP方法
    ALLOW_HEADERS: list[str] = ["*"]  # 允许的请求头
    ALLOW_CREDENTIALS: bool = True  # 是否允许携带cookie
    CORS_EXPOSE_HEADERS: list[str] = ["X-Request-ID"]
    RUNTIME_CONFIG_CACHE_TTL: float = 1.0  # 演示模式/IP名单的进程内缓存秒数

    # ================================================= #
    # ******************* 登录认证配置 ****************** #
    # ================================================= #
    SECRET_KEY: str = "fastapiadmin-dev-secret-key-do-not-use-in-production"  # JWT密钥（必须通过环境变量 SECRET_KEY 设置，无默认值）
    ALGORITHM: str = "HS256"  # JWT算法（未配置非对称密钥时使用）
    JWT_ALGORITHM: str = "RS256"  # 配置私钥/公钥后使用的非对称算法
    JWT_KEY_ID: str = "v1"  # 当前签名密钥 kid
    JWT_PRIVATE_KEY: str = ""  # 可直接注入 PEM；生产建议用 PATH
    JWT_PUBLIC_KEY: str = ""  # 可直接注入 PEM；生产建议用 PATH
    JWT_PRIVATE_KEY_PATH: str = ""  # RS256 私钥 PEM 路径
    JWT_PUBLIC_KEY_PATH: str = ""  # RS256 公钥 PEM 路径
    JWT_PREVIOUS_KEY_ID: str = ""  # 轮换前旧密钥 kid
    JWT_PREVIOUS_PUBLIC_KEY_PATH: str = ""  # 轮换前旧公钥 PEM 路径（仅验签）
    JWT_ALLOW_LEGACY_HS256: bool = False  # 仅迁移期临时允许旧 HS256 token 验签
    JWT_REQUIRE_ASYMMETRIC: bool = False  # 生产为 True：缺少私钥/公钥时拒绝启动
    ACCESS_TOKEN_EXPIRE_SECONDS: int = 60 * 15  # access_token过期时间(秒)15 分钟
    REFRESH_TOKEN_EXPIRE_SECONDS: int = 60 * 60 * 24 * 7  # refresh_token过期时间(秒)7 天
    TOKEN_TYPE: str = "Bearer"  # token类型（RFC 6750 标准大小写）
    TOKEN_SLIDING_EXPIRE: bool = True  # 是否启用滑动过期(用户操作时自动续期)
    SESSION_MAX_LIFETIME_SECONDS: int = 60 * 60 * 24 * 30  # 会话绝对存活上限(秒)30 天，滑动续期不得超过该上限
    REFRESH_TOKEN_REUSE_GRACE_SECONDS: int = 10  # refresh token 轮换宽限期：并发标签页重试不误判盗用
    MAX_SESSIONS_PER_USER: int = 0  # 0=允许多点登录；1=新登录踢掉该用户旧会话
    SINGLE_SESSION_BYPASS_DEMO: bool = True  # 演示环境（DEMO_ENABLE=true）不执行单会话踢出
    DEMO_ENABLE: bool = False  # 演示环境开关（compose/env 可覆盖；系统参数 demo_enable 亦有效）
    # ================================================= #
    # ******************* DBOS 配置 ******************* #
    # ================================================= #
    DBOS_SYSTEM_DATABASE_URL: str | None = None  # DBOS system database；生产必须显式配置
    DBOS_APPLICATION_NAME: str = "fastapiadmin"  # DBOS 应用名，仅允许小写字母/数字/中划线/下划线
    DBOS_SYSTEM_SCHEMA: str = "dbos"  # DBOS 系统表 schema；与业务表隔离
    DBOS_APP_VERSION: str | None = None  # 不填则使用 VERSION
    DBOS_CANVAS_QUEUE_NAME: str = "fastapiadmin-canvas"
    DBOS_CANVAS_WORKER_CONCURRENCY: int = 4
    DBOS_CANVAS_GLOBAL_CONCURRENCY: int = 16
    DBOS_HISTORY_RETENTION_DAYS: int = 30
    DBOS_HISTORY_CLEANUP_BATCH_SIZE: int = 500
    DBOS_HISTORY_CLEANUP_CRON: str = "0 0 4 * * ?"
    GENCODE_WRITE_ENABLED: bool = True  # 代码生成「写入本地」总开关；生产环境建议显式关闭
    REFRESH_COOKIE_NAME: str = "fa_refresh_token"  # Web refresh token HttpOnly Cookie 名
    REFRESH_COOKIE_PATH: str = "/api/v1/system/auth"  # Cookie 作用路径（仅认证接口）
    REFRESH_COOKIE_SAMESITE: str = "lax"  # 同站 Lax；前后端跨站部署时设 none（同时必须 HTTPS）
    REFRESH_COOKIE_DOMAIN: str = ""  # 可选 Cookie 域；同站部署留空即可
    REFRESH_COOKIE_SECURE: bool | None = None  # None=prod 自动 Secure；内网纯 HTTP 部署显式 false
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60  # 登录限流窗口(秒)
    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 10  # 限流窗口内单 IP 最大登录尝试次数

    # ================================================= #
    #  ****************** 数据加密配置 ***************** #
    # ================================================= #
    DATA_ENCRYPTION_KEY: str | None = None  # 数据加密主密钥(建议 openssl rand -hex 32)；未配置时由 SECRET_KEY 经 HKDF 派生
    DATA_ENCRYPTION_OLD_KEYS: str = ""  # 轮换后的旧主密钥列表(逗号分隔)，仅用于解密历史数据

    # ================================================= #
    # ******************** 数据库配置 ******************* #
    # ================================================= #
    DATABASE_ECHO: bool | Literal["debug"] = False  # 是否显示SQL日志
    ECHO_POOL: bool | Literal["debug"] = False  # 是否显示连接池日志
    POOL_SIZE: int = 10  # 连接池大小
    MAX_OVERFLOW: int = 20  # 最大溢出连接数
    POOL_TIMEOUT: int = 30  # 连接超时时间(秒)
    POOL_RECYCLE: int = 1800  # 连接回收时间(秒)
    POOL_USE_LIFO: bool = True  # 是否使用LIFO连接池
    POOL_PRE_PING: bool = True  # 是否开启连接预检
    AUTOCOMMIT: bool = False  # 是否自动提交（映射 SQLAlchemy sessionmaker(autocommit=...)）
    AUTOFLUSH: bool = False  # 是否自动刷新（映射 SQLAlchemy sessionmaker(autoflush=...)）
    AUTOFETCH: bool | None = None  # AUTOFLUSH 别名（优先级高于 AUTOFLUSH，兼容旧环境变量名）
    EXPIRE_ON_COMMIT: bool = False  # 是否在提交时过期

    # MySQL/PostgreSQL数据库连接
    DATABASE_TYPE: Literal["mysql", "postgres", "sqlite"] = "mysql"
    DATABASE_HOST: str = "localhost"
    DATABASE_PORT: int = 3306
    DATABASE_USER: str = "root"
    DATABASE_PASSWORD: str = ""
    DATABASE_NAME: str = "fastapiadmin"

    # ================================================= #
    # ******************** Redis配置 ******************* #
    # ================================================= #
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB_NAME: int = 1
    REDIS_USER: str = ""
    REDIS_PASSWORD: str = ""
    REDIS_HEALTH_CHECK_INTERVAL: int = 20  # Redis 健康检查间隔（秒，对应 async_pool 的 health_check_interval）
    REDIS_DEFAULT_CACHE_TTL: int = 86400  # RedisCURD.set() 默认 TTL（秒，24 小时）

    # ================================================= #
    # ******************** 验证码配置 ******************* #
    # ================================================= #
    CAPTCHA_ENABLE: bool = True  # 是否启用验证码
    CAPTCHA_EXPIRE_SECONDS: int = 60 * 1  # 验证码过期时间(秒) 1分钟
    CAPTCHA_MIN_VERIFY_SECONDS: float = 0.2

    # ================================================= #
    # ******************** 时区配置 ******************** #
    # ================================================= #
    TIMEZONE: str = "Asia/Shanghai"  # 对外展示时区；数据库内部统一存 UTC

    # ================================================= #
    # ******************* 任务调度配置 ****************** #
    # ================================================= #
    SCHEDULER_ALLOW_CODE_EXEC: bool = False  # 是否允许定时任务执行用户提交的代码块(exec)。等同远程代码执行能力，默认关闭，仅在显式配置为 true 时启用

    # ================================================= #
    # ******************* 口令策略配置 ****************** #
    # ================================================= #
    PASSWORD_MIN_LENGTH: int = 6
    PASSWORD_MAX_LENGTH: int = 128
    PASSWORD_IMPORT_DEFAULT: str = "123456"

    # ================================================= #
    # ***************** 第三方 OAuth 登录（可选）********* #
    # ================================================= #
    # 第三方自动注册默认角色：3=普通用户，禁止默认赋予管理员 [2]
    OAUTH_DEFAULT_ROLE_CODES: list[str] = ["USER"]  # 第三方自动注册默认角色 code（不依赖自增 ID）
    OAUTH_FRONTEND_FALLBACK: str = "http://127.0.0.1:5173/login"
    OAUTH_GITHUB_CLIENT_ID: str = ""
    OAUTH_GITHUB_CLIENT_SECRET: str = ""
    OAUTH_GITEE_CLIENT_ID: str = ""
    OAUTH_GITEE_CLIENT_SECRET: str = ""
    OAUTH_WECHAT_OPEN_APP_ID: str = ""
    OAUTH_WECHAT_OPEN_APP_SECRET: str = ""
    OAUTH_QQ_APP_ID: str = ""
    OAUTH_QQ_APP_SECRET: str = ""
    OAUTH_STATE_TTL: int = 600  # OAuth state 参数过期时间（秒）
    # 生产回跳域名白名单（**不再是通配符 "*"**）：OAuth 回调域名必须命中其中之一。
    # 非生产环境通常用 localhost/容器域名登录，故默认一并放行本机与回环地址；生产可按需收敛。
    OAUTH_ALLOWED_HOSTS: list[str] = ["service.fastapiadmin.com", "*.fastapiadmin.com", "localhost", "127.0.0.1", "[::1]"]

    # ================================================= #
    # *************** 微信小程序配置（可选）************** #
    # ================================================= #
    WX_MINI_APP_ID: str = ""  # 小程序 AppID
    WX_MINI_APP_SECRET: str = ""  # 小程序 AppSecret
    WX_MINI_ACCESS_TOKEN_CACHE_TTL: int = 7000  # access_token Redis 缓存秒数（微信上限 7200，留 200s 余量）
    WX_PHONE_AUTO_REGISTER: bool = True  # 微信手机号登录未匹配用户时是否自动注册

    # ================================================= #
    # *************** 阿里云短信登录（可选）************* #
    # ================================================= #
    SMS_PROVIDER: str = "aliyun"  # 当前仅实现阿里云短信
    SMS_ACCESS_KEY_ID: str = ""
    SMS_ACCESS_KEY_SECRET: str = ""
    SMS_SIGN_NAME: str = ""  # 短信签名
    SMS_TEMPLATE_CODE: str = ""  # 验证码模板 CODE
    SMS_CODE_TTL_SECONDS: int = 300
    SMS_SEND_INTERVAL_SECONDS: int = 60
    SMS_MAX_VERIFY_ATTEMPTS: int = 5
    SMS_DAILY_LIMIT_PER_PHONE: int = 10

    # ================================================= #
    # ******************* 外部 HTTP（httpx）******************* #
    # ================================================= #
    HTTPX_DEFAULT_TIMEOUT: float = 10.0  # 对外 HTTP 请求默认超时（秒）

    # ================================================= #
    # ********************* 日志配置 ******************* #
    # ================================================= #
    OPERATION_RECORD_METHOD: list[str] = [
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "HEAD",
        "OPTIONS",
    ]  # 需要记录的请求方法

    # ================================================= #
    # ******************* Gzip压缩配置 ******************* #
    # ================================================= #
    GZIP_MIN_SIZE: int = 1000  # 最小压缩大小(字节)
    GZIP_COMPRESS_LEVEL: int = 9  # 压缩级别(1-9)

    # ================================================= #
    # ******************* 安全中间件配置 ****************** #
    # ================================================= #
    ALLOWED_HOSTS: list[str] = ["service.fastapiadmin.com", "*.fastapiadmin.com"]  # 允许访问的主机名列表（生产域名）
    # 容器内健康检查走 http://localhost:8001、本地直连调试都需要 Host: localhost/127.0.0.1/[::1]；
    # 该放行范围由下面的开关控制——生产若不需要（例如健康检查改走 127.0.0.1 之外的内部域名）可置 False。
    ALLOW_LOCALHOST_HOSTS: bool = True
    LOCALHOST_HOSTS: list[str] = ["localhost", "127.0.0.1", "[::1]"]  # ALLOW_LOCALHOST_HOSTS=True 时自动并入 ALLOWED_HOSTS

    # 接口白名单（无需认证即可访问的接口路径，支持 * 开头表示前缀匹配）
    WHITE_API_LIST_PATH: list[str] = [
        "/api/v1/system/auth/login",
        "/api/v1/system/auth/token/refresh",
        "/api/v1/system/auth/captcha/get",
        "/api/v1/system/auth/captcha/slider/complete",
        "/api/v1/system/auth/logout",
        "/api/v1/system/auth/wx-login",
        "/api/v1/system/auth/wx-phone-login",
        "/api/v1/system/param/info",
        "/api/v1/system/dict/info",
        "/api/v1/system/user/current/info",
        "/api/v1/system/notice/available",
        "/api/v1/monitor/health",
        "/metrics",
    ]

    # ================================================= #
    # ***************** 静态文件配置 ***************** #
    # ================================================= #
    STATIC_URL: str = "/static"  # 访问路由

    # ================================================= #
    # ***************** 动态文件配置 ***************** #
    # ================================================= #
    UPLOAD_FILE_PATH: Path = Path("static/upload")  # 上传目录
    UPLOAD_MACHINE: str = "A"  # 上传机器标识
    ALLOWED_EXTENSIONS: list[str] = [  # 允许的文件类型
        ".gif",
        ".jpg",
        ".jpeg",
        ".png",
        ".ico",
        ".xls",
        ".xlsx",
    ]
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 最大文件大小(10MB)
    MAX_REQUEST_BODY_SIZE: int = 25 * 1024 * 1024  # FastAPI 请求体上限（含 multipart）
    MAX_FORM_FIELDS: int = 200  # 表单非文件字段上限
    MAX_FORM_FILES: int = 20  # 表单文件数量上限
    MAX_FORM_PART_SIZE: int = 5 * 1024 * 1024  # 单个非文件表单字段上限
    AI_CHAT_MAX_CONCURRENCY: int = 4  # 同时执行的 AI 对话非流式请求上限
    AI_WORKFLOW_PARALLEL_MAX_CONCURRENCY: int = 4  # AI Workflow 并行分支最多同时执行数
    AI_CHAT_RATE_LIMIT_PER_MINUTE: int = 20  # 单用户每分钟 AI 对话请求上限（<=0 关闭）
    AI_CHAT_RATE_LIMIT_PER_DAY: int = 500  # 单用户每日 AI 对话请求上限（<=0 关闭）
    AI_CHAT_MAX_MESSAGE_LENGTH: int = 8000  # 单条 AI 对话消息最大字符数
    AI_CHAT_TOKEN_QUOTA_PER_DAY: int = 200_000  # 单用户每日 AI 对话 Token 配额（<=0 关闭）
    AI_MCP_ALLOW_STDIO: bool = False  # 是否允许通过 MCP stdio 在服务端执行本地命令（默认关闭）
    FASTAPI_OTEL_ENABLED: bool = False  # FastAPI 原生 OpenTelemetry
    FASTAPI_OTEL_CONSOLE_EXPORTER: bool = False  # 本地体验：控制台输出 Span
    FASTAPI_OTEL_SERVICE_NAME: str = "fastapiadmin"  # OTel service.name
    FASTAPI_OTEL_METRICS: bool = False  # 记录 HTTP 请求指标
    FASTAPI_OTEL_LOGS: bool = False  # 记录校验失败/未处理异常日志
    FASTAPI_OTEL_OPERATION_SPANS: bool = True  # 依赖、端点、序列化、后台任务 Span
    FASTAPI_OTEL_AUTO_CONFIGURE: bool = False  # 从 OTEL_* 环境变量自动加 OTLP exporter
    FASTAPI_OTEL_EXCLUDE_PATHS: str = "/monitor/health/check,/docs,/redoc,/openapi.json"

    # ================================================= #
    # ***************** Swagger配置 ***************** #
    # ================================================= #
    SWAGGER_CSS_URL: str = "static/swagger/swagger-ui/swagger-ui.css"
    SWAGGER_JS_URL: str = "static/swagger/swagger-ui/swagger-ui-bundle.js"
    REDOC_JS_URL: str = "static/swagger/redoc/bundles/redoc.standalone.js"
    FAVICON_URL: str = "static/image/favicon.ico"

    # ================================================= #
    # ******************* AI大模型配置 ****************** #
    # ================================================= #
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = ""
    OPENAI_BASE_URL: str = ""  # API Base URL，如 https://api.minimax.chat/v1
    # Agno 运行时能力开关（按需开启，失败时 Agno 自身降级，不阻断主回答）
    AI_ENABLE_USER_MEMORY: bool = True  # 跨会话用户记忆：自动提取、注入上下文
    AI_ENABLE_SESSION_SUMMARY: bool = True  # 长会话摘要：压缩历史、注入上下文
    AI_ENABLE_TOOL_COMPRESSION: bool = True  # 工具结果压缩：控制长工具输出占用上下文
    AI_ENABLE_COMPACTION: bool = True  # 上下文压缩：长会话超过阈值后折叠历史
    AI_COMPACTION_AT_TOKENS: int = 150000  # 触发压缩的 token 阈值
    AI_COMPACTION_TOKEN_BUDGET: int = 60000  # 压缩后保留的 token 预算
    AI_ENABLE_REASONING: bool = False  # 深度推理：更慢更贵，默认关闭（需配置 AI_REASONING_MODEL）
    AI_REASONING_MODEL: str = ""  # Agno 3 推理模型；留空则关闭推理
    AI_ENABLE_TRACING: bool = True  # Agno OpenTelemetry 轨迹落库
    # 知识库：独立 PostgreSQL + pgvector，不占用业务 MySQL
    VECTOR_DATABASE_URL: str = ""
    VECTOR_TABLE_NAME: str = "fastapiadmin_knowledge"
    FASTEMBED_MODEL: str = "BAAI/bge-small-zh-v1.5"
    FASTEMBED_DIMENSIONS: int = 512

    @model_validator(mode="after")
    def _merge_localhost_hosts(self) -> "Settings":
        """按开关把 localhost/回环地址并入 ALLOWED_HOSTS。

        健康检查与本地联调需要 ``Host: localhost``；把它们做成可配置项（而不是无条件写死），
        生产可以用 ``ALLOW_LOCALHOST_HOSTS=False`` 收敛 Host 头校验范围。

        返回:
        - Settings: 自身（pydantic after-validator 约定）。
        """
        if self.ALLOW_LOCALHOST_HOSTS:
            for host in self.LOCALHOST_HOSTS:
                if host not in self.ALLOWED_HOSTS:
                    self.ALLOWED_HOSTS.append(host)
        return self

    # ================================================= #
    # ******************* 动态配置 ******************* #
    # ================================================= #
    @property
    def ALLOW_ORIGINS(self) -> list[str]:
        """根据环境动态返回 CORS 允许的域名列表。

        安全默认（见 backend/audit-security.md S9）：
        - 非生产环境：返回 ``["*"]``，保留本地联调便利；
        - 生产环境：只接受**显式配置**的域名清单。未配置、或清单里只有通配符 ``"*"`` 时返回空列表
          （空列表 = 不下发任何跨域许可响应头；同源部署的 Web 端不受影响），并打 warning 提示运维配置。
          历史行为是"未配置就回落 ``["*"]``"，叠加 ``ALLOW_CREDENTIALS=True`` 等价于允许任意站点
          带凭据跨域访问。
        """
        if self.ENVIRONMENT != EnvironmentEnum.PROD:
            return ["*"]

        origins = [origin.strip() for origin in (self.PROD_CORS_ORIGINS or "").split(",") if origin.strip()]
        if "*" in origins:
            origins = [origin for origin in origins if origin != "*"]
            self._warn_insecure_cors(
                "生产环境 CORS 不允许通配符 '*'（与 ALLOW_CREDENTIALS=True 组合会放行任意站点带凭据跨域），已忽略该值；请显式配置 PROD_CORS_ORIGINS",
            )
        if not origins:
            message = "生产环境未显式配置 PROD_CORS_ORIGINS，已按安全默认拒绝全部跨域请求（同源部署不受影响）；如需跨域请在 .env.prod 中配置 PROD_CORS_ORIGINS"
            if self.CORS_STRICT_STARTUP:
                # 严格模式：宁可启动失败，也不要带着"跨域被全量拒绝"的隐性配置上线
                raise RuntimeError(f"CORS_STRICT_STARTUP=True 且 {message}")
            self._warn_insecure_cors(message)
        return origins

    @staticmethod
    def _warn_insecure_cors(message: str) -> None:
        """输出安全告警（日志不可用时静默，绝不影响配置读取）。

        参数:
        - message (str): 告警内容。

        返回:
        - None
        """
        # 延迟导入：app.core.logger 会反向 import 本模块，模块级导入会形成循环依赖
        try:
            from app.core.logger import logger

            logger.warning(message)
        except Exception:  # noqa: BLE001 - 告警失败不得影响配置读取
            pass

    # ================================================= #
    @property
    def REDIS_URI(self) -> str:
        """构建 Redis 连接 URI（供 slowapi / 其他模块复用）。"""
        return build_redis_url(
            username=self.REDIS_USER,
            password=self.REDIS_PASSWORD,
            host=self.REDIS_HOST,
            port=self.REDIS_PORT,
            db=self.REDIS_DB_NAME,
        )

    @property
    def MIDDLEWARE_LIST(self) -> list[str | None]:
        MIDDLEWARES: list[str | None] = [
            "app.core.middlewares.CustomHTTPSRedirectMiddleware"
            if self.ENVIRONMENT == EnvironmentEnum.PROD and self.HTTPS_REDIRECT_ENABLED
            else None,
            "app.core.middlewares.CustomTrustedHostMiddleware"
            if self.ENVIRONMENT == EnvironmentEnum.PROD and self.TRUSTED_HOST_ENABLED
            else None,
            "app.core.middlewares.CustomCORSMiddleware",
            "app.core.middlewares.RequestLogMiddleware",
            "app.core.middlewares.CustomGZipMiddleware",
            "app.core.middlewares.CorrelationIdMiddleware",  # 请求上下文
        ]
        return MIDDLEWARES

    @property
    def ASYNC_DB_URI(self) -> str:
        if self.DATABASE_TYPE not in ("mysql", "postgres", "sqlite"):
            raise ValueError(f"数据库驱动不支持: {self.DATABASE_TYPE}, 异步数据库请选择 mysql、postgres、sqlite")
        db_connect: str = ""
        if self.DATABASE_TYPE == "mysql":
            db_connect = build_sqlalchemy_url(
                "mysql+aiomysql",
                username=self.DATABASE_USER,
                password=self.DATABASE_PASSWORD,
                host=self.DATABASE_HOST,
                port=self.DATABASE_PORT,
                database=self.DATABASE_NAME,
                query={"charset": "utf8mb4"},
            )
        elif self.DATABASE_TYPE == "postgres":
            db_connect = build_sqlalchemy_url(
                "postgresql+asyncpg",
                username=self.DATABASE_USER,
                password=self.DATABASE_PASSWORD,
                host=self.DATABASE_HOST,
                port=self.DATABASE_PORT,
                database=self.DATABASE_NAME,
            )
        else:
            name = self.DATABASE_NAME if self.DATABASE_NAME.endswith(".db") else f"{self.DATABASE_NAME}.db"
            db_connect = f"sqlite+aiosqlite:///{name}"
        return db_connect

    @property
    def DB_URI(self) -> str:
        if self.DATABASE_TYPE not in ("mysql", "postgres", "sqlite"):
            raise ValueError(f"数据库驱动不支持: {self.DATABASE_TYPE}, 同步数据库请选择 mysql、postgres、sqlite")
        db_connect: str = ""
        if self.DATABASE_TYPE == "mysql":
            db_connect = build_sqlalchemy_url(
                "mysql+pymysql",
                username=self.DATABASE_USER,
                password=self.DATABASE_PASSWORD,
                host=self.DATABASE_HOST,
                port=self.DATABASE_PORT,
                database=self.DATABASE_NAME,
                query={"charset": "utf8mb4"},
            )
        elif self.DATABASE_TYPE == "postgres":
            db_connect = build_sqlalchemy_url(
                "postgresql+psycopg",
                username=self.DATABASE_USER,
                password=self.DATABASE_PASSWORD,
                host=self.DATABASE_HOST,
                port=self.DATABASE_PORT,
                database=self.DATABASE_NAME,
            )
        else:
            name = self.DATABASE_NAME if self.DATABASE_NAME.endswith(".db") else f"{self.DATABASE_NAME}.db"
            db_connect = f"sqlite:///{name}"
        return db_connect

    @property
    def FASTAPI_CONFIG(self) -> dict[str, Any]:
        return {
            "debug": self.DEBUG,
            "title": self.TITLE,
            "version": self.VERSION,
            "description": self.DESCRIPTION,
            "summary": self.SUMMARY,
            "docs_url": None,
            "redoc_url": None,
            "max_body_size": self.MAX_REQUEST_BODY_SIZE,
            "form_limits": {
                "max_fields": self.MAX_FORM_FIELDS,
                "max_files": self.MAX_FORM_FILES,
                "max_part_size": self.MAX_FORM_PART_SIZE,
            },
            "responses": {
                200: {"description": "成功"},
                400: {"description": "请求参数错误"},
                401: {"description": "未认证"},
                403: {"description": "未授权"},
                404: {"description": "资源不存在"},
                422: {"description": "请求参数验证错误"},
                500: {"description": "服务器内部错误"},
            },
        }


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(_env_file=ENV_DIR / f".env.{os.getenv('ENVIRONMENT', 'dev')}")  # pyright: ignore[reportCallIssue]


settings = get_settings()
