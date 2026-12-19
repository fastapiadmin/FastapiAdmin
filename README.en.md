<div align="center">
     <p align="center">
          <img src="./frontend/web/public/logo.png" width="150" height="150" alt="logo" />
     </p>
     <h1>FastApiAdmin <sup style="background-color: #28a745; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.4em; vertical-align: super; margin-left: 5px;">v3.4.1</sup></h1>
     <h3>🚀 One codebase for Web, H5 and Mini Program — AI code generation + RBAC + Docker, ready to ship</h3>
     <p>An enterprise full-stack foundation built on <b>FastAPI + Vue3 + TypeScript</b>: shared types, complete permissions, one source for all surfaces.</p>
     <p align="center">
          <a href="https://github.com/fastapiadmin/FastapiAdmin.git" target="_blank">
               <img src="https://img.shields.io/github/stars/fastapiadmin/FastapiAdmin?style=social" alt="GitHub Stars">
          </a>
          <a href="https://github.com/fastapiadmin/FastapiAdmin/forks" target="_blank">
               <img src="https://img.shields.io/github/forks/fastapiadmin/FastapiAdmin?style=social" alt="GitHub Forks">
          </a>
          <a href="https://gitee.com/fastapiadmin/FastapiAdmin.git" target="_blank">
               <img src="https://gitee.com/fastapiadmin/FastapiAdmin/badge/star.svg?theme=dark" alt="Gitee Stars">
          </a>
          <a href="https://gitee.com/fastapiadmin/FastapiAdmin.git" target="_blank">
               <img src="https://gitee.com/fastapiadmin/FastapiAdmin/badge/fork.svg?theme=dark" alt="Gitee Forks">
          </a>
          <a href="https://atomgit.com/fastapiadmin/FastapiAdmin" target="_blank">
               <img src="https://atomgit.com/fastapiadmin/FastapiAdmin/star/badge.svg" alt="AtomGit G-Star">
          </a>
          <br>
          <a href="https://gitee.com/fastapiadmin/FastapiAdmin/blob/master/LICENSE" target="_blank">
               <img src="https://img.shields.io/badge/License-MIT-orange" alt="License">
          </a>
          <a href="https://github.com/fastapiadmin/FastapiAdmin/commits" target="_blank">
               <img src="https://img.shields.io/github/commit-activity/m/fastapiadmin/FastapiAdmin?style=flat&label=commits" alt="Commit Activity">
          </a>
          <img src="https://img.shields.io/badge/Python-≥3.12-blue">
          <img src="https://img.shields.io/badge/NodeJS-≥20.0-blue">
          <img src="https://img.shields.io/badge/MySQL-≥8.0-blue">
          <img src="https://img.shields.io/badge/Redis-≥7.0-blue">
     </p>

English | [简体中文](./README.md)

</div>

<p align="center">
  <img src="./skills/fastapiadmin-dev/assets/docs/demo.gif" alt="30-second demo: one table to Web / H5 / mini program CRUD" width="880" />
</p>
<p align="center">
  <b>30 seconds: one table → typed backend + frontend code → Web / H5 / mini program</b><br/>
  <a href="https://service.fastapiadmin.com/web">Live demo</a> ·
  <a href="https://service.fastapiadmin.com">Docs</a> ·
  <a href="https://github.com/fastapiadmin/FastapiAdmin">GitHub</a>
</p>

> If this project saves you time, please give it a ⭐ Star so more developers can find it.

## 🤖 Working with AI

Give the repo to your AI coding assistant and it starts from [`AGENTS.md`](./AGENTS.md) (read by Codex, Claude Code, Cursor, Copilot, Trae, CodeBuddy, WorkBuddy and others; `CLAUDE.md` imports the same content). It points to [`AI-QUICKSTART.md`](./skills/fastapiadmin-dev/references/AI-QUICKSTART.md) and the [`fastapiadmin-dev` skill](./skills/fastapiadmin-dev/SKILL.md) — project map, conventions, commands and verification. Self-check: `node scripts/validate-skills.mjs`. Skills index: [`skills/README.md`](./skills/README.md).

## 🖥️ Screenshots

**Web**

![Dashboard](frontend/web/public/dashboard.png)

**Workflow orchestration (demo)**: canvas, branches, node config and run panel

![Workflow orchestration](./skills/fastapiadmin-dev/assets/docs/workflow-demo.gif)

**Mobile (H5 / Mini Program / App from one codebase)**

<p>
<img src="frontend/web/public/app_login.png" width="180" alt="Login with puzzle verification" />
<img src="frontend/web/public/app_home.png" width="180" alt="Mobile workbench" />
<img src="frontend/web/public/app_mine.png" width="180" alt="Profile" />
</p>

> All surfaces share one brand token set: logo, primary colors, radii, spacing, dark-mode layers, and destructive-action semantics.

## 💡 Why FastapiAdmin?

| You Need | FastapiAdmin | Django Admin | Frontend-Only |
|----------|:-----------:|:-----------:|:-------------:|
| 🎯 **Ready-to-use** admin system | ✅ | ⚠️ Limited | ❌ UI only |
| ⚡ **FastAPI async** high-performance backend | ✅ | ❌ Sync-first | ❌ No backend |
| 🔐 **RBAC** menu/button/data level permissions | ✅ | ❌ Basic | ❌ |
| 🤖 **Code generator** (table → full CRUD) | ✅ | ❌ | ❌ |
| 📱 **Mobile** (H5 + Mini Program) included | ✅ | ❌ | ❌ |
| 🐳 **Docker** one-click deploy (Nginx + SSL) | ✅ | ❌ | ❌ |

> 👉 Full comparison: [Why FastapiAdmin?](https://service.fastapiadmin.com/en/guide/why)

### ✅ A good fit for

- Teams that need a usable enterprise admin / operations system in **1–4 weeks**;
- Projects that want **shared frontend/backend types** and less API glue;
- Products that must cover **Web admin + mobile / mini program** with one domain model;
- Teams that need code generation, RBAC, audit logs and scheduled jobs as a foundation.

### ⚠️ Not a good fit for

- Full IM requirements (files, recall, read receipts, multi-device sync);
- Real-time chat / scheduling that must horizontally scale from day one (currently single-instance by design).

## 🍪 Live Demo

| | URL | Account |
|---|-----|---------|
| 💻 Web | [service.fastapiadmin.com/web](https://service.fastapiadmin.com/web) | `admin` / `123456` |
| 📱 Mobile | [service.fastapiadmin.com/app](https://service.fastapiadmin.com/app) | `admin` / `123456` |
| 📖 Official Docs | [service.fastapiadmin.com](https://service.fastapiadmin.com) | No login |

## 🚀 5–15 Minute Quick Start

```bash
# 1. Clone
git clone https://github.com/fastapiadmin/FastapiAdmin.git

# 2. Configure environments
cp backend/env/.env.example backend/env/.env.dev
cp frontend/web/.env.development.example frontend/web/.env.development

# 3. Start backend (auto-creates tables + seed data on first run)
cd backend && uv sync && uv run main.py run --env=dev

# 4. Start frontend
cd ../frontend/web && pnpm install && pnpm run dev

# ✅ Open http://127.0.0.1:5180, login with admin/123456
```

> First launch creates tables and demo data automatically. Backend defaults to `8001`, frontend to `5180`. Use Alembic migrations and dedicated secrets in production.

| Requirements | |
|-------------|------|
| Python ≥ 3.12 | Node.js ≥ 20 + pnpm |
| MySQL 8.0+ / PostgreSQL 14+ | Redis 6.x / 7.x |

### 🐳 Or: One-Command Docker Deployment

```bash
./deploy.sh local    # auto-creates docker/.env (random secrets), a self-signed SSL cert and the Web build, then starts the stack
```

> Requires Docker (with Compose) and pnpm; then open `https://localhost/web/` (self-signed certificate — accept the browser warning on first visit).
> For ports, SSL certificates and frontend builds, see the [Docker deployment guide](docker/README.md).

## 📦 Structure

```
FastapiAdmin/            # Monorepo full-stack project
├─ backend/              # FastAPI backend (Pydantic 2.0 + SQLAlchemy + Alembic)
├─ frontend/
│   ├── web/             # Vue3 Web (Element Plus + TypeScript)
│   ├── app/             # UniApp Mobile (H5 + Mini Program + App)
│   └── docs/            # VitePress website/documentation
├─ docker/               # Docker Compose deploy (Nginx + SSL)
├─ deploy.sh             # One-click deploy script
├─ AGENTS.md             # AI coding entry (CLAUDE.md imports the same content)
├─ skills/                                 # Agent Skills: skills/<name>/SKILL.md
├─ .codex/ .trae/ .claude/ ...             # per-editor project skill entries (symlinks → skills/)
└─ LICENSE               # MIT
```

## 🧱 Tech Stack

| Layer | Technology |
| --- | --- |
| Backend | FastAPI · Pydantic 2 · SQLAlchemy 2 · Alembic · Redis |
| Web | Vue 3 · TypeScript · Vite · Element Plus · Pinia · Tailwind |
| Mobile | UniApp · Vue 3 · Wot Design Uni |
| AI | Agno · FastEmbed · pgvector · pluggable model providers |
| Deploy | Docker Compose · Nginx · SSL |

## 📌 Built-in Features

> **200+ REST endpoints** · MySQL / PostgreSQL / SQLite · modular plugin discovery

### Core Modules (always enabled, cannot be removed)

| Module | Capabilities |
|--------|-------------|
| 📊 Dashboard | Workbench, Analytics |
| ⚙️ System Management | Users, Roles, Menus, Departments, Positions, Dicts, Config, Notices, Tickets, Versions |
| 👀 Monitoring | Online users, Server monitoring, Cache monitoring |
| 📝 Logs | Operation audit |
| 🧰 Dev Tools | API Docs |

### Extension Modules

| Module | Capabilities |
|--------|-------------|
| 🧩 Task Management | Scheduled tasks + visual workflow orchestration (built-in business nodes) |
| 🔧 Code Generator | Table → full frontend/backend code |
| 🤖 AI Agent Center | Agents / Teams / Skills / MCP servers |
| 🧠 AI Chat | Agno conversations, memory, knowledge base and traces |
| 💬 Internal Chat | Text-only private / group chat between users (WebSocket real-time push + unread badge) |

## 🚦 Deployment Notes

- **Chat scope**: Internal chat is positioned as **lightweight internal communication** — text-only messages. **No file transfer, recall, read receipts, or multi-device sync (IM features)**. For strong IM needs, integrate mature products such as WeCom / DingTalk / Feishu.
- **Single-instance deployment**: Real-time features (internal chat WebSocket, scheduled task scheduler) rely on in-memory connections and local scheduling within a single instance — please deploy as a **single instance**. For horizontal scaling, integrate Redis Pub/Sub or a message queue yourself.
- **Key security**: Configure all third-party keys (AI, cloud storage, etc.) in the `backend/env/.env.*` environment variables. **Never commit them to the repository or store them in the database**.
- **Database migrations**: Manage schema changes with Alembic migrations in production (`uv run alembic upgrade head`); `create_all` is only a fallback for first-time initialization.
- **Knowledge vector DB**: Compose includes a dedicated `postgres-vector` (pgvector/pg16). Set `VECTOR_DB_PASSWORD` before deployment. The first knowledge-base use downloads the FastEmbed model into the `model_cache` volume; see [Docker deployment](docker/README.md#知识库--pgvector-部署说明) for model download, migrations and troubleshooting.

<details>
<summary><b>Production deployment & operations (click to expand)</b></summary>

### Architecture

| Component | Role | Public port |
| --- | --- | --- |
| nginx | TLS termination, static sites, `/api/v1` reverse proxy | 80 / 443 |
| backend | FastAPI / uvicorn (1 worker, non-root) | 127.0.0.1:8001 only |
| mysql | MySQL 8.0, volume `mysql_data` | 127.0.0.1:3306 only |
| redis | Redis 7 (sessions/cache/rate limit) | 127.0.0.1:6379 only |

Server layout: `/home/FastapiAdmin/docker` (compose, nginx, env), backups in `/home/FastapiAdmin/backups`. The server never receives source or builds; artifacts/images are built locally and delivered via `deploy.sh`.

### Deploy

```bash
./deploy.sh web        # build + deploy Web admin
./deploy.sh app        # build + deploy mobile H5
./deploy.sh backend    # build MySQL image locally -> transfer -> recreate backend
./deploy.sh all
./deploy.sh verify     # verify public endpoints
./deploy.sh rollback web|app|backend
```

Every deploy backs up to `backups/<tag>-<timestamp>` first; backup failure aborts the deploy. Only changed containers are recreated.

### Secrets and rotation

`SECRET_KEY`, `DATA_ENCRYPTION_KEY`, and `DATA_ENCRYPTION_OLD_KEYS` live in the server-side `docker/.env` (never committed). To rotate: append the old data key to `DATA_ENCRYPTION_OLD_KEYS`, generate new values with `openssl rand -hex 32`, recreate backend, verify old ciphertext still decrypts, then remove obsolete old keys. Changing `SECRET_KEY` invalidates all existing tokens.

### Operations

- Daily health check: `systemctl list-timers fa-health-check.timer`; logs in `/var/log/fa-health.log`.
- Inspect: `docker compose ps`, `docker logs --tail 100 backend`, `docker inspect backend --format '{{.State.Health.Status}}'`.
- TLS certificates: `docker/nginx/ssl/server.pem`; replace cert/key then `docker exec nginx nginx -s reload`.
- Config format: `list[str]` fields must use JSON array literals (e.g. `OAUTH_ALLOWED_HOSTS=["example.com"]`), not comma-separated strings, or backend fails at startup.

### Known gaps

See [`skills/fastapiadmin-dev/references/COVERAGE-PLAN.md`](skills/fastapiadmin-dev/references/COVERAGE-PLAN.md). Remaining: data-scope coverage on delete/clear/status paths, frontend i18n consistency and about 63% backend coverage.

</details>

## 📷 More Screenshots

| Login + puzzle verification | Code Generator | AI Assistant |
| ---- | -------- | ------- |
| ![Login](frontend/web/public/login.png) | ![Code Generator](frontend/web/public/gencode.png) | ![AI](frontend/web/public/ai.png) |

> Screenshots come from the current release: light theme, real API data and the latest brand visuals.

## ❓ FAQ

**Q: Login says the captcha is invalid?**  
A: Make sure Redis is running, then complete the puzzle verification. The development credentials are `admin / 123456`.

**Q: Can I use only the Web app?**  
A: Yes. `frontend/web` runs independently; the mobile project is optional.

**Q: How should production initialize the database?**  
A: Run `uv run alembic upgrade head`; do not rely on `create_all`.

## 📖 Documentation

- 🌐 [Official Docs](https://service.fastapiadmin.com) — Full guides, architecture, custom development
- 📁 Sub-project READMEs: [backend](backend/README.md) · [web](frontend/web/README.md) · [mobile](frontend/app/README.md) · [Docker](docker/README.md)

## 🤝 Contributing

Issues and PRs are welcome! See [Contributing Guide](https://service.fastapiadmin.com/en/about/contributing).

## 👥 Community

<p>
<img src="frontend/web/public/group.png" width="200" height="260" style="margin-right:30px"/>
<img src="frontend/web/public/wechatPay.jpg" width="200" height="260" />
</p>

## ⭐ Star History

[![Star History Chart](https://api.star-history.com/svg?repos=fastapiadmin/FastapiAdmin&type=Date)](https://star-history.com/#fastapiadmin/FastapiAdmin&Date)

## 👥 Contributors

> Thank you to all contributors who have contributed code to FastapiAdmin.

<a href="https://github.com/fastapiadmin/FastapiAdmin/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=fastapiadmin/FastapiAdmin"/>
</a>

## 🙏 Acknowledgments

> If you find this project useful, please give it a ⭐️ Star!

- Backend: [FastAPI](https://fastapi.tiangolo.com/) · [Pydantic](https://docs.pydantic.dev/) · [SQLAlchemy](https://www.sqlalchemy.org/) · [APScheduler](https://github.com/agronholm/apscheduler)
- Frontend: [Vue3](https://vuejs.org/) · [TypeScript](https://www.typescriptlang.org/) · [Vite](https://vitejs.dev/) · [Element Plus](https://element-plus.org/)
- Mobile: [UniApp](https://uniapp.dcloud.net.cn/) · [Wot Design Uni](https://wot-ui.cn/)
- AI: [Agno](https://github.com/agno-agi/agno)
