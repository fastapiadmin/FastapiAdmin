# FastapiAdmin 3.5.0

发布日期：2026-12-13

## 核心升级

```text
FastAPI  0.138.2 → 0.168.0
Starlette 0.52.1 → 1.10.0
```

## FastAPI 新能力

### 请求体与表单限制

```text
MAX_REQUEST_BODY_SIZE = 25MB
MAX_FORM_FIELDS = 200
MAX_FORM_FILES = 20
MAX_FORM_PART_SIZE = 5MB
```

### AI 依赖并发限制

```text
AI_CHAT_MAX_CONCURRENCY = 4
AI_WORKFLOW_PARALLEL_MAX_CONCURRENCY = 4
```

`AI_CHAT_MAX_CONCURRENCY` 覆盖聊天、知识库问答、团队运行、Workflow 运行/恢复和 Eval Suite；`AI_WORKFLOW_PARALLEL_MAX_CONCURRENCY` 限制单次 AI Workflow 运行中 parallel 分支的同时执行数，避免分支过多时耗尽数据库连接池。

### 原生 OpenTelemetry

默认关闭，可选择：

```text
console exporter（本地体验）
OTLP exporter（Jaeger/Tempo/Grafana）
```

支持 tracing / metrics / logs / operation spans / exclude / auto_configure。

### root_path 与反向代理

```text
Nginx 剥离 /api/v1
后端 Uvicorn root_path=/api/v1
```

修复了 `/api/v1/api/v1/...` 双前缀问题，并同步修正容器健康检查路径。

### 前端托管

```python
app.frontend("/", directory=..., check_dir="auto")
```

## 权限与数据修复

- 角色权限按钮命名去重
- 部门/菜单不再提供无法后端强制的列权限
- AI 页面、会话、运行记录、代码生成接入接口列脱敏
- 工单按钮权限不再被启动初始化误清空
- 增加工单权限回归测试

## 依赖策略

本轮只升级 FastAPI 相关依赖，其他依赖保持稳定：

```text
SQLAlchemy 2.0.51
Pydantic 2.12.5
Redis 7.1.0
OpenAI 2.46.0
```

除非有明确安全修复、实际缺陷或业务需要的功能，否则不做大版本升级。

## 验证

```text
后端完整测试：887 passed, 159 skipped
前端测试：99 passed
前端类型检查：通过
样式边界：通过
CI：通过
演示环境健康：code=0
```

## PostgreSQL 默认部署

生产数据库由 MySQL 切换为 PostgreSQL：

```text
业务库：fastapiadmin
向量库：fastapiadmin_vectors
实例：postgres-vector（pgvector/pg16）
```

MySQL 保留为可选 compose profile：

```bash
docker compose --profile mysql up -d mysql
```

默认不再启动 MySQL。迁移脚本：

```bash
SOURCE_MYSQL_URL=... TARGET_PG_URL=... python -m app.scripts.migrate_mysql_to_pg
```

迁移前必须备份 MySQL；脚本会临时移除外键、复制、恢复外键并重置序列。
