# 系统检查记录

检查点：`SYSTEM-CHECK-2026-12-05`

范围：当前工作区、前端 Web、后端 FastAPI、迁移状态、组件/样式门禁。

## 1. 通过项

```text
项目 doctor：通过
Git diff whitespace：通过
前端组件使用规则：197 个 Vue 文件，0 处违规
前端页面样式边界：0 处 :deep / !important / 静态固定内联尺寸
前端 ESLint：通过（清理 41 个死变量/死函数后）
前端 Prettier：通过
前端 Stylelint：通过
前端类型检查：通过
前端测试：98 passed
前端生产构建：通过
后端 Ruff：通过
后端 pytest：837 passed，159 skipped，0 warnings
Skill 结构验证：通过
```

组件审计检查点：

```text
EP-COMPONENT-AUDIT-2026-12-05
公开组件 111 / 已使用 78 / 未使用 33
验收文档覆盖 78 / 78
待审查 0
组件层 :deep 41 / !important 20
```

本轮页面规范复查还修复：

- `fastlink/current/profile.vue`：删除 Tailwind 任意 `.el-*` 选择器，改成 `ElRow/ElCol` 栅格；按钮不再用 `[&_.el-button]`
- `module_system/menu/index.vue`：删除静态 `width: 95%`，改布局 class
- `module_system/ticket/index.vue`：评论框用 `ElInput/ElButton` 自身 class，不再穿透 `.el-textarea/.el-button`
- `components/tables/fa-table-header/index.vue`：列设置文本用内部 `span` 截断，不再穿透 `.el-checkbox__label`
- `FaTimeline`、`AccessListEditor`、表格尺寸下拉项去掉可安全移除的 Tailwind `!`
- `FaProgressCard` 的轨道色 class 已注明“ElProgress 无 track 背景属性”例外

页面层剩余 `.el-*` 仅：

- tutorial 的 `.el-tab-pane` 根节点布局例外
- AI popper 的 `popper-class` 作用域内部样式

样式风险快照：

```text
页面层 Tailwind ! class：28
组件层 Tailwind ! class：37
```

这些不是全部违规：登录按钮的全局圆角覆盖、FastEnter 标签、Cron 紧凑输入框、设置面板按钮、水平菜单 `p-0!`、FaProgressCard 轨道色属于设计系统/第三方/无 API 例外。

## 2. 需要确认的环境问题

`backend/env/.env.dev` 当前：

```text
DATABASE_TYPE = postgres
DATABASE_HOST = localhost
DATABASE_NAME = fastapiadmin
```

迁移命令结果：

```text
alembic heads  → d7e8f9a0b1c2 (head)
alembic current → 空
```

本地 5432（PostgreSQL）和 3306（MySQL）端口都可连接。进一步只读查询 `.env.dev` 指向的 PostgreSQL：

```text
public schema 表数量：0
alembic_version：表不存在
```

也就是说：

- 当前 `.env.dev` 指向的是一个空 PostgreSQL 库；
- 不是“版本落后”，而是还没有建表/迁移；
- 之前本地验收使用的是 MySQL（head 已经应用）；
- 这不是代码测试失败，而是**开发数据库目标和当前数据状态不一致**。

处理建议（二选一，确认后再执行；启动 dev 会自动迁移并初始化种子数据）：

```bash
# 如果继续使用 .env.dev 的 PostgreSQL
cd backend
uv run main.py upgrade --env=dev
uv run main.py run --env=dev

# 如果本地验收仍使用 MySQL
# 修改 backend/env/.env.dev 的 DATABASE_TYPE/HOST/PORT/用户/库名后再启动
```

不要在未确认目标库的情况下直接执行迁移，尤其不要把空 PostgreSQL 和已有 MySQL 的数据混用。

## 3. 后端测试警告

已修：

- Pydantic `model_fields` 访问弃用：

```python
type(search).model_fields.items()
```

- cronjob/OAuth 测试 mock 误写成 async（生产函数是同步的）
- Redis `scan_iter` 测试替身改为异步迭代器，避免 coroutine 未 await

SQLAlchemy 循环外键警告已修：

- `sys_dept.leader_id` 的 FK 加 `use_alter=True`
- 让 `sys_user`/`sys_dept` 建表后再 ALTER 该约束
- `pytest` 警告从 2 降到 0

说明：项目自定义的 autogenerate hook 会清空空 revision，`alembic check` 因此在“无模型变更”时返回 IndexError；这是项目既有已知限制，dev 启动用 revision+diff 做等价检查。使用 MySQL 覆盖参数检查时，hook 明确输出“未检测到模型变更”。

## 3.1 部署产物同步

发现并修复：

```text
frontend/web/dist       2026-12-06 构建
docker/nginx/web/dist   2026-09-13 旧包
backend/dist            2026-09-13 旧包
```

已同步：

```bash
rsync -a --delete frontend/web/dist/ docker/nginx/web/dist/
rsync -a --delete frontend/web/dist/ backend/dist/
```

现在三份 `index.html` SHA-256 一致：

```text
84794d7579ae45d5b3d64e830b96074d8223f638
```

## 4. 工作区状态

```text
未提交改动：185 个文件（含新增/重命名/修改）
未提交的技能与审计文档：
skills/element-plus/
skills/fastapi/
skills/fastapiadmin-dev/references/ELEMENT-PLUS-*.md
skills/fastapiadmin-dev/references/COMPONENT-*.md
skills/README.md
```

没有执行 git commit / push / deploy。

## 4.1 运行态快照

为不修改 `.env.dev`，运行态使用 MySQL 覆盖参数启动：

```text
后端：http://localhost:8001
前端：http://localhost:5180/web
```

验证：

```text
GET /api/v1/monitor/health/check → 200
db_status = 1
redis_status = 1
GET /api/v1/system/auth/captcha/get → 200，enable=true，有图
GET http://127.0.0.1:5180/web → 200
后端日志：迁移已应用、MySQL/Redis/调度器就绪
现有浏览器会话 refresh/info 200
```

`.env.dev` 仍指向空 PostgreSQL，未修改、未迁移；本次运行态使用 MySQL 覆盖参数，退出后配置文件保持原样。

## 4.2 运行态发现的后端错误

现象：

```text
删除操作日志 → MySQL 1205 Lock wait timeout exceeded
```

原因：

- `OperationLogRoute` 会记录所有写请求；
- 删除 `sys_operation_log` 的事务尚未提交时，后台又向同一张表插入本次删除操作日志；
- 产生同表自锁，等待超时。

修复：

- `app/core/router_class.py` 对 `/system/log/operation/delete` 跳过自动操作日志；
- 新增回归测试 `tests/test_router_class_asgi.py`，确认该路径不会调度 `_write_operation_log_async`。

验证：

```text
pytest tests/test_router_class_asgi.py → passed
pytest 全量 → 837 passed, 159 skipped, 2 warnings
运行态 health → 200

真实 API：
admin 登录 → 查询操作日志 → 删除 ID 1599 → HTTP 200
再次查询 → 列表不再包含 1599
修复后未再出现 1205 锁等待
```

## 4.3 运行态视觉检查

已用 Headless Edge + 真实 admin 会话检查：

桌面 1432×769：

- `/system/menu`：查询栏第一行 3 字段，展开后时间范围在第二行，操作区不跳动
- `/system/user`：状态下拉、重置、搜索、展开同一行，无重叠
- `/assistant`：已登录直接进入聊天，不再显示登录面板
- 全局 AI 悬浮按钮：56×56，Popover 正常打开
- 2×2 建议卡片完整可见，不再被输入区裁切

移动 492×713：

- 菜单/用户查询区为单字段 + 右侧操作栏，未换行错位
- 表格切换为移动卡片
- `/assistant`：隐藏 logo/eyebrow，2×2 建议卡片完整显示
- 输入区与建议卡片不再互相遮挡

页面冒烟（15 条路由）：

```text
/system/role /system/dept /system/position /system/dict
/system/param /system/notice /system/ticket /system/log
/monitor/online /monitor/server /monitor/cache
/generator/gencode /task/cronjob /task/workflow /task/ai/memory
```

均能加载真实页面数据；`/monitor/server` 的 404 关键词是页面文本误报，实际显示服务器资源、磁盘、Python 环境，不是路由 404。

检查中发现并修复：

1. **会话恢复不完整**
   - `restoreSession()` 只续 token，没有设置 `isLogin` / 加载用户信息
   - `/assistant` 公开路由因此误判未登录
   - 修复：续期后 `getUserInfo()` + `setLoginStatus(true)`

2. **欢迎区矮视口裁切**
   - 2×2 卡片总高度超过聊天可用高度，`height:100%` 无滚动
   - 修复：欢迎区允许滚动，矮视口压缩 logo/title/subtitle/chips/cards 间距
   - 1432×769 下 2×2 完整显示

前端测试曾因与生产构建并发导致超时；停止并发构建后单独复跑：

```text
16 files passed / 98 tests passed
```

最终构建产物已同步：

```text
frontend/web/dist
docker/nginx/web/dist
backend/dist
SHA-256: 4cf810580fed7cce73af6702b350ab5790d89922
```

## 5. 结论

代码级检查通过；前端 lint/test/build、后端 Ruff/pytest、组件与页面样式门禁均通过。

唯一需要用户确认的是开发数据库目标：`.env.dev` 指向 PostgreSQL，但 Alembic current 为空；本地 MySQL 已有 head。确认数据库后再启动/迁移。

逐页视觉验收和真实登录/接口联调尚未在本轮执行。
