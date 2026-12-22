# AGENTS.md

FastapiAdmin 的 AI 编码入口。根目录的 `AGENTS.md` 是各编辑器 AI 助手（Codex、Claude Code、Cursor、Copilot、Trae、CodeBuddy、WorkBuddy 等）的通用入口。

开始修改前，按顺序读：

1. [`skills/fastapiadmin-dev/references/AI-QUICKSTART.md`](skills/fastapiadmin-dev/references/AI-QUICKSTART.md) — 5 分钟了解目录、启动、按任务找文件、验证矩阵
2. [`skills/fastapiadmin-dev/SKILL.md`](skills/fastapiadmin-dev/SKILL.md) — 全栈开发规范，按任务读对应章节
3. 按任务加载对应技能（均在 `skills/<name>/SKILL.md`，索引见 [`skills/README.md`](skills/README.md)）：

| 任务 | 先读 |
| --- | --- |
| 后端：FastAPI / SQLAlchemy / Alembic / 权限 / 迁移 / 测试 | [`skills/fastapi/SKILL.md`](skills/fastapi/SKILL.md) |
| Web 前端：Element Plus / 表格 / 对话框 / 样式 | [`skills/element-plus/SKILL.md`](skills/element-plus/SKILL.md) |
| Web 页面视觉打磨 / “去 AI 味” / 设计评审 | [`skills/frontend-polish/SKILL.md`](skills/frontend-polish/SKILL.md) |
| 移动端 frontend/app（uni-app）：页面 / 路由 / 请求 / 状态 / 全局反馈 | [`skills/fastapiadmin-dev/references/APP-CONVENTIONS.md`](skills/fastapiadmin-dev/references/APP-CONVENTIONS.md) + [`skills/alova-api-module/SKILL.md`](skills/alova-api-module/SKILL.md)、[`skills/uni-page-generator/SKILL.md`](skills/uni-page-generator/SKILL.md) 等 |
| 用 Playwright 在浏览器中验证页面 | [`skills/webapp-testing/SKILL.md`](skills/webapp-testing/SKILL.md) |
| 安全审计 / 输入与鉴权 | [`skills/security-and-hardening/SKILL.md`](skills/security-and-hardening/SKILL.md) |
| 计划、调试、TDD、代码审查 | [`skills/superpowers/SKILL.md`](skills/superpowers/SKILL.md) |

## 工程速览

| 目录 | 说明 | 技术栈 |
| --- | --- | --- |
| `backend/` | 后端（Python ≥ 3.12，uv） | FastAPI + SQLAlchemy + Alembic + Redis |
| `frontend/web/` | Web 管理后台（Node ≥ 20，pnpm） | Vue3 + Vite + TypeScript + Element Plus + Tailwind |
| `frontend/app/` | 移动端 / 小程序 | uni-app |
| `frontend/docs/` | 官网文档 | VitePress |
| `skills/` | AI 技能包（不参与运行时） | Agent Skills |
| `docker/` | 部署编排 | docker compose |

- 后端模块在 `backend/app/modules/<模块>/<功能>/`，包含 `controller.py`、`service.py`、`crud.py`、`model.py`、`schema.py`；路由注册在 `backend/app/api/v1/routers.py`。新增模块后需要重启后端。
- 后端测试在 `backend/tests/`，按 `app/` 的模块路径镜像（`tests/ai/` ↔ `app/modules/ai/`），约定见 [`backend/tests/README.md`](backend/tests/README.md)。
- Web 的 API 在 `frontend/web/src/api/module_x/`，页面在 `frontend/web/src/views/module_x/`；列表/表单优先复用 `useTable`、`FaTable`、`FaSearchBar`、`useCrudForm`、`FaDialog` 等现成 hooks 与组件。
- 移动端 `frontend/app` 的约定见 [`skills/fastapiadmin-dev/references/APP-CONVENTIONS.md`](skills/fastapiadmin-dev/references/APP-CONVENTIONS.md)：`src/pages` 主包 + `src/subPages` 分包、`definePage` 路由、`src/api/module_<模块>/`（Alova）、`src/store/{name}Store.ts`（Pinia）、全局反馈用 `useGlobalToast` / `useGlobalMessage`。对应技能：`alova-api-module`、`global-feedback`、`pinia-store-generator`、`uni-page-generator`、`vue-composable-creator`、`wot-router-usage`。
- 各编辑器入口（`.codex/skills`、`.trae/skills`、`.claude/skills`、`.cursor/skills`、`.agents/skills`、`.github/skills`、`.codebuddy/skills`、`.workbuddy/skills`）都是指向 `skills/` 的相对软链。**只改 `skills/`，不要往入口里复制内容**。

## 常用命令

```bash
# 后端
cd backend
uv sync
uv run main.py run --env=dev
uv run main.py revision -m "变更说明"   # 改 model 后生成迁移
uv run main.py upgrade --env=dev
uv run ruff check app --no-fix && uv run pytest

# Web
cd frontend/web
pnpm install
pnpm dev
pnpm run type-check && pnpm run test
pnpm run build:prod                      # 样式 / 布局变更后

# 技能与入口自检
node scripts/validate-skills.mjs
node skills/fastapiadmin-dev/scripts/validate-skill.mjs
node skills/fastapiadmin-dev/scripts/doctor.mjs
```

默认账号 `super` / `admin` / `user`，密码 `123456`；后端默认 `8001`，Web 默认 `5180`，接口前缀 `/api/v1`。

## 硬性要求

- **先读技能再动手**；约定不清楚先问用户，不要猜。
- **不改凭据**：口令、密钥、SSH 认证方式不写进仓库或文档；`git push`、部署 / 重建镜像、删数据、重启服务器、清理历史等不可逆操作，先说明影响并取得当次确认。
- 改 model 必须新增 Alembic 迁移（不改历史迁移，保持单 head）。
- 后端响应统一 `SuccessResponse` + `ResponseSchema[T]`，业务错误用 `CustomException`；接口必须挂 `AuthPermission([...])`。
- 跨模块只通过对方的 `service` 访问，不要直接 import 别的 feature 的 `model` / `crud`；`service` 不得 import controller / router。守卫测试在 `backend/tests/test_module_boundary_guard.py`。
- Web 页面禁止 `:deep` / `!important` / `.el-*` 选择器；图标用 `FaSvgIcon` / 图标组件，不写字符串 icon；中英文文案同步改 `locales/langs/zh.json`、`en.json`。
- 新行为要补测试；以命令退出码为准，不要用“页面能打开”或截断的输出当作通过。改动相关的验证跑完再汇报。
- 技能目录保持 `skills/<name>/SKILL.md` 一层结构，不要嵌套；改完跑 `node scripts/validate-skills.mjs`。

## 更多资料

- 完整规范与协作红线：[`skills/fastapiadmin-dev/SKILL.md`](skills/fastapiadmin-dev/SKILL.md)
- 贡献与提交信息约定：[`CONTRIBUTING.md`](CONTRIBUTING.md)
- 技能索引与编辑器入口说明：[`skills/README.md`](skills/README.md)
- 验证覆盖计划：[`skills/fastapiadmin-dev/references/COVERAGE-PLAN.md`](skills/fastapiadmin-dev/references/COVERAGE-PLAN.md)
