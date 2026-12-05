# AI 快速上手

目标：让一个没有上下文的 AI 在 5 分钟内知道“项目怎么跑、改动放哪里、怎么验证”。

## 1. 先记住边界

```text
backend/        后端
frontend/web/   Web 管理后台
frontend/app/   移动端 / 小程序
frontend/docs/  官网 / VitePress 文档站
docker/         部署编排
deploy.sh       一键部署
skills/fastapiadmin-dev/          AI 技能、规范、品牌源文件、维护脚本
```

- `skills/fastapiadmin-dev/` **不参与运行时**，不要把业务代码放进去。
- `frontend/docs` 属于前端工程，不要移到 skill。
- 改代码前先确认是否需要迁移、权限、菜单、i18n、Web/App 双端同步。

## 2. 本地启动

后端：

```bash
cd backend
uv sync
uv run main.py run --env=dev
```

Web：

```bash
cd frontend/web
pnpm install
pnpm dev
```

官网：

```bash
cd frontend/docs
pnpm install
pnpm dev
```

默认账号：`super` / `admin` / `user`，密码 `123456`。
后端通常 `8001`，Web 通常 `5180`。

## 3. 按任务找文件

| 任务 | 先看 |
| --- | --- |
| 新增后端 CRUD 模块 | `backend/app/modules/system/dict/`；路由注册 `backend/app/api/v1/routers.py` |
| 修改现有接口 | 对应模块 `controller.py` → `service.py` → `crud.py` / `schema.py` |
| 新增 Web 页面 | `frontend/web/src/views/module_system/` 现有页面；API 放 `src/api/module_x/` |
| 列表 / 表单 | 复用 `useTable`、`FaTable`、`FaSearchBar`、`useCrudForm`、`FaDialog` |
| 按钮权限 | 后端 `模块:资源:操作`；前端 `v-hasPerm` |
| 菜单/路由 | 后台菜单管理；路由由 `router/guards.ts` + `MenuProcessor` 动态生成 |
| 数据库变更 | 改 model → `uv run main.py revision -m "说明"` → `upgrade --env=dev` |
| 品牌/颜色/token | `skills/fastapiadmin-dev/assets/`；不要手改生成文件 |
| 部署 | 根目录 `./deploy.sh web|backend|all`，先读 `docker/README.md` |

## 4. 验证矩阵

| 改动 | 最低验证 |
| --- | --- |
| 后端 Python | `cd backend && uv run ruff check app --no-fix && uv run pytest` |
| Web TS/Vue | `cd frontend/web && pnpm run type-check && pnpm run test` |
| Web 样式/布局 | 上述 + `pnpm run build:prod` + 浏览器桌面/窄屏检查 |
| 官网 | `cd frontend/docs && pnpm run build` |
| 品牌 | `node skills/fastapiadmin-dev/scripts/check-brand-consistency.mjs` |
| 部署脚本 | 先读脚本 diff，不直接对生产执行 |

> 源码修好不等于产物修好。涉及线上页面时必须重新构建对应 dist，再按 `SKILL.md` 第 9 节同步。

## 5. AI 协作规则

1. 先读本文件，再按任务读 `../SKILL.md` 对应章节，不要一次吞完整规范。
2. 不确定需求先问，不要猜业务口径。
3. 不伪造修复：必须实际执行请求、查看返回、清理测试数据。
4. 破坏性操作先确认：部署、`git push`、合并 `master`、删除数据、轮换凭据。
5. 改完给结论时说明：改了什么、验证了什么、还有什么风险。
6. 先找现成组件、hook、工具函数，再考虑新增。
7. 同时评估 Web 与 App 的跨端影响；文档站改动保持中英同步。

## 6. 常见坑

- 菜单 `route_name` 必须与页面 `defineOptions({ name })` 一致，否则 KeepAlive/工作栏异常。
- 目录路由不要挂组件，出口 KeepAlive 只有一层。
- 有 WebSocket/定时器/全局监听的页面必须处理 `onActivated` / `onDeactivated`。
- 后端动态路由只在启动时发现，新增模块后需重启。
- 生成文件不要手改：`*_brand-tokens.generated.*` 由 `skills/fastapiadmin-dev/assets/tokens.json` 生成。
- 部署前确认未提交改动是否要一起发布。

## 7. 自检

```bash
node skills/fastapiadmin-dev/scripts/validate-skill.mjs
node skills/fastapiadmin-dev/scripts/doctor.mjs
```

前者验证 Skill 标准结构，后者检查核心目录、关键文件、Node/pnpm/uv 和本地 env 是否存在，不读取密钥。

更多：

- 完整工程约定：[`../SKILL.md`](../SKILL.md)
- 更多规范：[`../SKILL.md`](../SKILL.md)
- 品牌规范：[`DESIGN-SPEC.md`](./DESIGN-SPEC.md)
- 界面规范：[`UI-ENGINEERING-SPEC.md`](./UI-ENGINEERING-SPEC.md)
- 样式与组件使用：[`FRONTEND-STYLE-SPEC.md`](./FRONTEND-STYLE-SPEC.md)
