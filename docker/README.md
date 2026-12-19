# FastapiAdmin 部署说明

> **与仓库根文档的关系**：项目总览、快速开始、演示账号等请以 [根目录 README.md](../README.md) 为准；**本文档**侧重 Docker 部署的详细操作。

## 项目结构

```
docker/
├── backend/                # 后端服务配置
│   └── Dockerfile          # 后端 Dockerfile（依赖安装 + 代码复制，配合根 .dockerignore）
├── nginx/                  # Nginx 配置
│   ├── nginx.conf          # Nginx 配置文件
│   ├── ssl/                # SSL 证书目录（放置 server.key / server.pem，.gitignore 已排除）
│   ├── web/                # 前端静态文件（构建后自动放置 dist/）
│   └── app/ + docs/        # 移动端 H5 / 文档站点（按需启用）
├── mysql/                  # MySQL 持久化 & 初始化
│   ├── init/               # 首次启动时执行的 SQL 脚本（可选）
│   └── data/               # 数据库数据文件（自动生成）
├── redis/                  # Redis 持久化 & 配置
│   ├── conf/
│   │   └── redis.conf      # Redis 持久化配置文件
│   └── data/               # Redis 数据文件（自动生成）
├── pgvector/               # 向量库持久化（生产绑定 ./pgvector/data 时）
├── model-cache/            # FastEmbed 模型缓存（生产绑定 ./model-cache 时）
├── docker-compose.yaml     # Docker Compose 编排文件
├── .env                    # 环境变量配置文件（.gitignore 已排除）
├── .env.example            # 环境变量示例文件
└── README.md               # 本文档
```

> `.gitkeep` 仅用于保留空目录结构，不包含任何实际内容。

## 部署准备

### 系统依赖

- Docker (>= 20.10)
- Docker Compose (v2，Docker 内置的 `docker compose` 命令)
- 如需构建前端：Node.js (>= 18) 和 npm / pnpm

### 环境配置

1. **配置环境变量**

   ```bash
   cp docker/.env.example docker/.env
   chmod 600 docker/.env  # 限制权限，防止其他用户读取密码
   ```

   主要配置项：

   | 变量 | 必填 | 默认值 | 说明 |
   |------|------|--------|------|
   | `MYSQL_ROOT_PASSWORD` | 是 | - | MySQL root 密码 |
   | `MYSQL_DATABASE` | 否 | `fastapiadmin` | 数据库名 |
   | `MYSQL_USER` | 否 | `fastapiadmin` | 数据库用户 |
   | `MYSQL_PASSWORD` | 是 | - | 数据库密码 |
   | `REDIS_PASSWORD` | 是 | - | Redis 密码 |
   | `BACKEND_PORT` | 否 | `8001` | 后端服务宿主机端口 |
   | `HTTP_PORT` | 否 | `80` | HTTP 宿主机端口 |
   | `HTTPS_PORT` | 否 | `443` | HTTPS 宿主机端口 |
   | `DEPLOY_ENV` | 否 | `prod` | 部署环境（dev/prod） |
   | `BACKEND_IMAGE_TAG` | 否 | `3.0.0` | 后端镜像标签 |
   | `NGINX_SERVER_NAME` | 否 | `service.fastapiadmin.com` | Nginx 域名 |
   | `VECTOR_DB_PASSWORD` | 生产必填 | `fastapiadmin_vectors`（仅本地兜底） | 独立 PostgreSQL/pgvector 密码，必须与 MySQL/Redis 密码不同 |
   | `VECTOR_DB_PORT` | 否 | `5433` | 向量库仅绑定 `127.0.0.1` |
   | `VECTOR_TABLE_NAME` | 否 | `fastapiadmin_knowledge` | 知识库向量表名 |
   | `FASTEMBED_MODEL` | 否 | `BAAI/bge-small-zh-v1.5` | FastEmbed 模型 |
   | `FASTEMBED_DIMENSIONS` | 否 | `512` | embedding 维度，必须与模型一致 |
   | `HF_ENDPOINT` | 否 | `https://hf-mirror.com` | 首次下载模型的 HuggingFace 镜像 |

2. **SSL 证书配置**（可选，但生产环境必须）

   ```bash
   # 自签名证书（测试用）：
   openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
     -keyout docker/nginx/ssl/server.key \
     -out docker/nginx/ssl/server.pem \
     -subj "/CN=service.fastapiadmin.com"

   # 生产环境请使用正规 CA 签发的证书
   ```

## 知识库 / pgvector 部署说明

知识库使用**独立的 PostgreSQL + pgvector**，不复用业务 MySQL。

### 服务

`docker-compose.yaml` 已内置：

```text
postgres-vector   pgvector/pgvector:pg16
  ├─ 数据库：fastapiadmin_vectors
  ├─ 用户：fastapiadmin
  ├─ 容器端口：5432
  └─ 宿主机端口：127.0.0.1:${VECTOR_DB_PORT:-5433}
```

后端会自动注入：

```text
VECTOR_DATABASE_URL=postgresql+psycopg://fastapiadmin:<VECTOR_DB_PASSWORD>@postgres-vector:5432/fastapiadmin_vectors
VECTOR_TABLE_NAME
FASTEMBED_MODEL
FASTEMBED_DIMENSIONS
FASTEMBED_CACHE_PATH=/home/.cache/fastembed
HF_HOME=/home/.cache/huggingface
HF_ENDPOINT
```

### 启动

```bash
cp docker/.env.example docker/.env
# 编辑 MYSQL/ REDIS / VECTOR_DB_PASSWORD，不要使用示例值
chmod 600 docker/.env

cd docker
docker compose --env-file .env up -d
```

服务健康：

```bash
docker compose ps postgres-vector
docker compose exec -T postgres-vector pg_isready -U fastapiadmin -d fastapiadmin_vectors
```

pgvector 扩展通常由后端首次初始化知识库时自动创建；如需手动确认：

```bash
docker compose exec -T postgres-vector \
  psql -U fastapiadmin -d fastapiadmin_vectors \
  -c "CREATE EXTENSION IF NOT EXISTS vector;"
```

### FastEmbed 模型缓存

首次使用知识库时才会下载 embedding 模型，成功后缓存到 `model_cache` 卷（容器内 `/home/.cache`），重启不会重复下载。

```text
服务器不能直连 huggingface.co 时，保留：
HF_ENDPOINT=https://hf-mirror.com
```

如需提前预热，首次部署后触发一次知识库查询/写入，确认日志出现模型下载完成。

### 升级 / 清理

```bash
# 只升级后端，不删除向量数据
docker compose up -d --no-deps --build backend

# 注意：会删除 MySQL、Redis、向量库和模型缓存，生产禁止随意执行
docker compose down -v
```

生产如果使用宿主机绑定目录，需要保证：

```text
pgvector/data  → postgres-vector 可写（Postgres UID 999）
model-cache/   → backend 运行用户可写（app UID 1000）
```

### 向量库排查

```bash
# 查看 pgvector 日志
docker compose logs -f postgres-vector

# 查看后端向量配置和知识库初始化日志
docker compose logs -f backend | grep -Ei "knowledge|vector|fastembed"

# 检查向量表
docker compose exec -T postgres-vector \
  psql -U fastapiadmin -d fastapiadmin_vectors \
  -c "SELECT extversion FROM pg_extension WHERE extname='vector';"
```

## 部署方式

### 方式一：统一部署脚本（推荐）

`deploy.sh` 同时支持两种模式：

**本机单机部署**（在仓库根目录，使用本机 Docker）：

```bash
./deploy.sh local    # 一键部署：自动生成 .env（随机口令）、自签 SSL、构建 Web，再 docker compose up -d --build
```

全新 clone 后无需手写配置：脚本会依次补齐 `docker/.env`（口令随机生成）、`docker/nginx/ssl` 自签证书、
`docker/nginx/web/dist` 前端产物，然后启动全栈并等待后端健康检查通过。成功后访问 `https://localhost/web/`
（自签证书，浏览器首次访问需点「继续」）。需要本机有：Docker（含 Compose，插件或 `docker-compose` 均可）、
openssl、pnpm（Node ≥20）。已有的 `.env` / 证书 / 前端产物不会被覆盖。
镜像平台默认 `linux/amd64`（x86 服务器）；Apple Silicon（ARM）机器首次生成 `.env` 时会自动设为
`linux/arm64`，已有 `.env` 可自行加 `DOCKER_PLATFORM=linux/arm64`。

**生产成品部署**（本机构建 → SSH 交付服务器，不在服务器构建源码）：

```bash
./deploy.sh web        # Web 管理后台
./deploy.sh app        # 移动端 H5
./deploy.sh backend    # MySQL 版后端镜像
./deploy.sh all        # 三样全发
./deploy.sh verify     # 公网验证（默认 https://service.fastapiadmin.com，可用 FA_SITE_URL 覆盖）
./deploy.sh backups    # 查看备份
./deploy.sh rollback web|app|backend
./deploy.sh prune      # 清理旧备份/镜像
```

服务器容器管理：

```bash
./deploy.sh start
./deploy.sh stop
./deploy.sh restart
./deploy.sh logs
./deploy.sh clean
```

生产模式要求本机可免密 SSH 到服务器，后端构建另需本机 Docker。每次成品部署前自动备份，失败即中止。

### 方式二：手动操作

```bash
cd docker

# 启动所有服务
docker compose --env-file .env up -d

# 查看状态
docker compose ps

# 查看日志
docker compose logs -f [service_name]

# 停止服务
docker compose down

# 仅重建某个服务
docker compose up -d --no-deps --build [service_name]
```

## 访问信息

部署完成后，可以通过以下地址访问：

| 服务 | 地址 |
|------|------|
| 前端 | `https://your-domain/web` |
| Swagger API 文档 | `https://your-domain/docs` |
| ReDoc API 文档 | `https://your-domain/redoc` |
| API 健康检查 | `https://your-domain/api/v1/monitor/health/check` |
| 后台登录 | 默认账号 `admin`，密码 `123456` |

> **注意**: `docs`（官网）和 `app`（移动端 H5）默认不参与部署，如需启用请取消 docker-compose.yaml 中相关卷挂载注释。

## 容器资源限制

| 服务 | CPU 限制 | 内存限制 | 内存预留 |
|------|----------|----------|----------|
| MySQL | 无限制 | 1 GB | 256 MB |
| postgres-vector | 无限制 | 建议 1 GB | 256 MB |
| Redis | 无限制 | 512 MB | 128 MB |
| Backend | 1 核 | 1 GB | 256 MB |
| Nginx | 0.5 核 | 256 MB | 64 MB |

如需调整，修改 `docker-compose.yaml` 中对应服务的 `deploy.resources` 字段。

## 日志管理

```bash
# 查看所有容器日志
./deploy.sh logs

# 查看实时日志
cd docker
docker compose logs -f [服务名]

# 服务名：backend, nginx, mysql, redis, postgres-vector
```

各容器的日志会被 Docker 自动轮转，限制为每个容器最多保留 3 个日志文件，每个最大 10MB。可在 `docker-compose.yaml` 中调整 `logging` 配置。

## 前端构建

构建前端有三种方式：

1. **本地构建后手动部署**（推荐）
   ```bash
   cd frontend/web
   npm install && npm run build
   cp -r dist ../docker/nginx/web/
   ```

2. **使用统一部署脚本**
   ```bash
   ./deploy.sh web      # 构建并发布 Web 成品
   ./deploy.sh app      # 构建并发布移动端 H5
   ./deploy.sh local    # 本机启动全套容器
   ```

## 生产部署建议

1. **移除开发卷挂载**：生产环境下，在 `docker-compose.yaml` 中注释掉 `backend` 服务的 `volumes` 挂载，使用镜像内自带的代码
2. **使用正规 SSL 证书**：将 CA 签发的证书替换 `nginx/ssl/` 下的文件
3. **修改域名**：在 `nginx/nginx.conf` 和 `.env` 中修改 `server_name`
4. **关闭调试**：确保 `.env` 中 `DEPLOY_ENV=prod`
5. **限制数据库端口**：生产环境建议注释 MySQL/Redis 的 `ports` 映射，仅通过容器内部网络访问

## 常见问题

| 问题 | 解决方案 |
|------|----------|
| 环境变量文件不存在 | 运行 `./deploy.sh local` 时会从 `.env.example` 自动生成（随机口令）；也可手动 `cp docker/.env.example docker/.env` 后按需修改 |
| 前端构建失败 | 建议在本地构建前端，将 `dist` 目录复制到 `docker/nginx/web/` 目录 |
| 容器启动失败 | `cd docker && docker compose logs [服务名]` 查看具体错误 |
| 数据库连接失败 | 确保 `.env` 中数据库配置正确，MySQL 容器正常运行 |
| 端口冲突 | 修改 `.env` 中的端口配置，重新部署 |
| MySQL 数据目录权限问题 | `sudo chown -R 999:999 docker/mysql/data && sudo chmod -R 755 docker/mysql/data` |
| 后端健康检查失败 | 确保 MySQL、Redis、postgres-vector 容器已就绪，查看后端日志：`docker compose logs backend` |
| 知识库首次检索超时 | 检查 `HF_ENDPOINT` 和服务器出网；模型首次下载需要额外时间 |
| `postgres-vector` unhealthy | 检查 `VECTOR_DB_PASSWORD` 是否包含 shell 特殊字符导致 URL 解析异常，或查看容器日志 |

## 安全建议

1. **修改默认密码**：部署后请修改 `.env` 中的密码
2. **保护 `.env` 文件**：已加入 `.gitignore`，请勿手动提交
3. **使用正规 SSL 证书**：生产中不要使用自签名证书
4. **限制端口访问**：通过防火墙只开放 80/443 端口
5. **及时更新**：定期执行部署脚本获取最新版本
6. **向量库独立密码**：`VECTOR_DB_PASSWORD` 不要与 MySQL/Redis 共用，且只绑定 `127.0.0.1` 或容器网络

## 版本更新

```bash
git pull && ./deploy.sh local    # 拉取最新代码 → 本机构建并重启容器
```


## 定时 AI 任务配置

`ai_task.prompt` 通过 Agno Agent 使用服务端 OpenAI 兼容接口，不再把密钥打进镜像。生产在 `docker/.env` 中配置：

```bash
OPENAI_API_KEY=sk-...
OPENAI_BASE_URL=https://api.example.com/v1
OPENAI_MODEL=gpt-4o-mini
```

修改后执行：

```bash
cd /home/FastapiAdmin/docker
docker compose up -d --force-recreate backend
```

未配置时任务会明确报错“未配置 OPENAI_API_KEY/OPENAI_MODEL”，不影响其他定时任务。

## OpenTelemetry / Jaeger（可选）

默认不启动，不影响现有部署。需要体验链路追踪时：

```bash
# 启动 Jaeger（仅本机端口）
docker compose --profile observability up -d jaeger

# 开启 FastAPI 原生 OTel，并指向 Jaeger
# 在 docker/.env 增加：
FASTAPI_OTEL_ENABLED=true
FASTAPI_OTEL_AUTO_CONFIGURE=true
OTEL_SERVICE_NAME=fastapiadmin
OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318

docker compose up -d backend
```

本机查看：

```text
http://127.0.0.1:16686
```

服务端只绑定本机，不直接暴露公网；远程查看请用 SSH 隧道：

```bash
ssh -L 16686:127.0.0.1:16686 root@<server>
```

## PostgreSQL 默认部署

业务库默认使用 PostgreSQL，与 `postgres-vector`（pgvector/pg16）共用实例，分别使用：

```text
fastapiadmin         业务库
fastapiadmin_vectors 向量库
```

### 新部署

```bash
cp .env.example .env
# 设置 POSTGRES_DB / POSTGRES_USER / VECTOR_DB_PASSWORD
docker compose up -d
```

`docker/postgres/init/01-create-business-db.sql` 会在全新数据卷首次启动时创建业务库。

### MySQL 可选

MySQL 已改为 profile，默认不启动、不再成为 backend 依赖：

```bash
docker compose --profile mysql up -d mysql
```

旧 MySQL 数据仅用于迁移/回滚，不参与默认部署。

### 从 MySQL 迁移

```bash
SOURCE_MYSQL_URL='mysql+pymysql://root:***@127.0.0.1:3306/fastapiadmin' \
TARGET_PG_URL='postgresql+psycopg://fastapiadmin:***@127.0.0.1:5432/fastapiadmin' \
python -m app.scripts.migrate_mysql_to_pg
```

脚本会复制业务表、Agno 表、临时移除外键、恢复外键、重置序列并校验行数。切换前必须备份源库。
