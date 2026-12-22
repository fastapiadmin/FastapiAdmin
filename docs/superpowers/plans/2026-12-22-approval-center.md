# 审批中心 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 交付一个能实际办成权限变更、敏感操作（导出 / 强制下线）和任务上线的审批中心。

**Architecture:** 新增 `task/approval` 后端模块，以申请单、审批步骤、事件三张表和固定模板注册表驱动；业务动作在最终同意后置 `executing` 并在事务外幂等执行，失败进入可重试状态。前端新增一个审批中心页面，复用现有权限、用户服务和消息中心。

**Tech Stack:** FastAPI, SQLAlchemy Async, Alembic, Pydantic, pytest, Vue 3, Element Plus, Pinia, Vitest.

**Spec:** [2026-12-22-approval-center-design.md](../specs/2026-12-22-approval-center-design.md)

## Global Constraints

- 跨模块只调用对方 service；新增接口统一 `AuthPermission` + `SuccessResponse`/`ResponseSchema`，业务错误 `CustomException`。改 model 必须加 Alembic 迁移，保持单 head。
- 中英文文案同步；页面禁止 `:deep` / `!important` / `.el-*` 选择器；展示图标用 `FaSvgIcon`。
- 写接口必须防重复处理；审批候选是提交时快照；申请人不可自审。
- 动作在 `executing` 事务提交后执行，失败必须留下可重试状态；通过、驳回、撤回、无效都不能显示为已通过。
- 最终通过以申请人当前权限和 data scope 执行业务动作，**不使用审批人的数据范围**。
- 验证命令：后端 `UV_CACHE_DIR=/tmp/uv-cache-test uv run --no-sync pytest -q ...`、`uv run --no-sync ruff check <changed> --no-fix`；Web `pnpm run type-check`、`pnpm run test`、`pnpm run build:prod`。

## Review Focus

- 同一申请单被两个审批人同时通过：只能有一个迁移并执行一次动作；第二个请求返回状态冲突。
- 最终通过前角色停用、已持有，或任务被改过 / 已启用：进入 `invalid`，不能写 `approved`，也不能动目标。
- 部门负责人为空 / 是申请人：跳过；没有候选审批人：不能提交。
- 动作失败（导出写入异常、DBOS schedule 同步异常）或进程在 `executing` 中断：状态是 `execution_failed`，管理员能重试且不重复生效。
- 导出超出申请人当前 data scope / 列权限，或非申请人/非 manage 用户尝试下载：拒绝。

---

### Task 1: 补审批数据模型与迁移

**Files:** Create `backend/app/modules/task/approval/__init__.py`, `model.py`, `backend/app/alembic/versions/2027_01_15_0000_add_task_approval.py`; Test `backend/tests/task/approval/test_approval_models.py`.

**Interfaces:** 定义 `ApprovalRequestModel`（`template_code/title/applicant_id/applicant_name/dept_id/payload/summary/status/current_step/total_steps/result/finished_time`）、`ApprovalStepModel`（`request_id/step_no/title/candidate_ids/status/handler_id/handler_name/comment/handled_time`）、`ApprovalEventModel`（`request_id/event/operator_id/operator_name/comment`）。

- [x] 写失败测试：导入三模型并断言状态默认值、表名、JSON 列类型；运行 pytest 看到 ModuleNotFound。
- [x] 实现三个 SQLAlchemy 模型，JSON 用 `JSONType`；状态字段用字符串并带默认值。
- [x] 写迁移：建三张表及索引；`sys_menu` 加入 `/task/approval` 的「审批中心」菜单、`module_task:approval:view` 和 `module_task:approval:manage`；view 授给现有启用角色，manage 只授给 ADMIN/SUPER_ADMIN；`upgrade` 可重复安全，`downgrade` 删除自己新增的数据。
- [x] 跑模型测试、`tests/test_migrations.py`、`ruff --no-fix`。

### Task 2: 模板验证与审批链解析

**Files:** Create `templates.py`, `schema.py`; Test `tests/task/approval/test_approval_templates.py`。

**Interfaces:**
- `validate_template_payload(template_code: str, payload: dict) -> ValidatedPayload`：校验三种模板字段并返回规范化 payload/summary/title。
- `async build_approval_chain(auth, db, template_code, payload) -> list[StepDraft]`：每步有 `title`、`candidate_ids`（去重，排除申请人，只取启用用户）；跳过空候选，空链抛 `CustomException`。
- 模板 code：`permission_change`、`sensitive_operation`、`task_publish`。

- [x] 写失败测试：缺 reason、空 role_ids、SUPER_ADMIN 角色、`force_offline` 缺 user_id、非法 target_type 都抛 `CustomException`；正常 payload 返回预期 title/summary。
- [x] 写失败测试：无 `leader_id` 的部门跳过；负责人是申请人跳过；管理员候选排除申请人；ADMIN 角色申请追加 SUPER_ADMIN 步；无任何候选时失败。
- [x] 实现 `templates.py` Pydantic 输入模型（含条件校验）；用 `UserService`/`DeptService` 的公开查询或新增的只读方法解析候选，不能直接 import 别的 feature 的 model/crud。
- [x] 跑模板测试与 `ruff --no-fix`。

### Task 3: 提交、查看、审批、撤回

**Files:** Create `service.py`, `controller.py`; Test `tests/task/approval/test_approval_flow.py`。Modify `backend/app/api/v1/routers.py`。

**Interfaces:**
- `ApprovalService.submit(auth, template_code, payload) -> int`
- `list_my / list_pending / list_handled / list_all` 返回 `PageResultSchema[ApprovalOutSchema]`；`pending_count`、`detail(auth,id)`。
- `approve(auth,id,comment)`、`reject(auth,id,comment)`、`cancel(auth,id)`：状态变化、步骤处理、事件、通知；最终一步先置 `executing`。

- [x] 写失败测试：本人可提交，无候选不能提交；列表只返回自己的；待我审批只返回当前步候选；非候选人不能通过/驳回；申请人不能自审；重复通过/通过后再驳回 409；非申请人不能撤回。
- [x] 实现提交：事务内插申请、step、event，状态 `pending`，计算 `current_step/total_steps`；按事件 `dedupe_key` 写待办消息。
- [x] 实现 approve/reject/cancel 的状态迁移，当前步骤候选校验，事件与消息；最终通过时把单置 `executing` 后进入 Task 4。
- [x] 控制器：`/task/approval` 下模板、my、pending、handled、all、count、detail、create、approve、reject、cancel；挂 `AuthPermission(["module_task:approval:view"])`，all/retry 再加 `module_task:approval:manage` 校验；注册进 `/task` 域。
- [x] 跑流程测试、模块边界守卫测试、`ruff --no-fix`。

### Task 4: 真实执行、失败重试与下载

**Files:** Create `effect.py`; Test `tests/task/approval/test_approval_effect.py`; Modify `service.py`、`controller.py`。

**Interfaces:** `async execute_approval(auth, request, db) -> dict`；`async retry(auth, id)`；`export_file_path(request_id) -> Path`；`download_export(auth, id)`。

- [x] 写失败测试：通过后用户确实新增角色（不是调用方任意数据范围）；越权角色/停用角色在最终复检置 `invalid`；强制下线会调用在线用户服务删除目标会话，不能命中自己/SUPER_ADMIN；任务启用调用节点服务 `batch_set_status` / 编排 `update` 的现有路径，被改动过的目标 `invalid`。
- [x] 实现 effect：按申请人 ID 重新构建 AuthSchema（当前权限 / 菜单 / data scope），不会拿审批人 auth；角色追加走 UserService，在线用户走 OnlineService，流程编排/节点走对应 Service；失败抛出并记录。
- [x] 导出：按模板筛选 + 申请人当前数据范围和列权限走 UserService，生成 xlsx 到私有 `backend/data/approval_exports/{request_id}.xlsx`；通过后 24h 内申请人/manage 可重复下载，过期 410；路径不能由用户传入。
- [x] `retry` 仅 manage，允许 `execution_failed` 或超过 60s 的 `executing`；调用同一幂等 effect；其他状态 409。
- [x] 跑 effect 测试、`ruff --no-fix`。

### Task 5: 审批中心前端页面

**Files:** Create `frontend/web/src/api/module_task/approval.ts`, `frontend/web/src/views/module_task/approval/index.vue`, `frontend/web/src/__tests__/approval-center.spec.ts`; Modify `frontend/web/src/locales/langs/{zh,en}.json` only if needed.

**Interfaces:** API 对象 `ApprovalAPI` 与后端 `/task/approval` 对齐；页面 tabs `mine/pending/handled/all`，`all` 仅 `hasAuth('module_task:approval:manage')` 显示。

- [x] 写失败测试：状态标签/空态/按钮可见性纯函数（`approval-state.ts` 导出 `statusText`、`canManage` 等），断言 `execution_failed` 不显示为已通过。
- [x] 实现 API 和页面：列表、详情抽屉、三种发起表单（权限角色多选、敏感操作 radio + 动态字段、任务上线类型 + 目标下拉）、通过/驳回（驳回必填意见）、撤回、重试、下载。
- [x] 中英文词条；使用现有 FaTablePage / FaDialog / FaForm / FaSvgIcon，不写内部 Element Plus 选择器。
- [x] 真实浏览器验证提交 → 待审批 → 通过 → 列表状态；`pnpm run type-check`、`pnpm run test`、构建。

### Task 6: 收尾验证

- [x] 跑后端相关 pytest（模块、模板、流程、effect、边界守卫、迁移）、`ruff --no-fix`、`git diff --check`。
- [x] 跑前端 type-check、全量测试、ESLint 变更文件、Prettier、样式边界、`pnpm run build:prod`。
- [x] 在本地真实 API 验证三模板各一条流程（含驳回、撤回、重复审批、失败重试）；核查消息通知和未读角标。
- [x] 汇总改动、验证结果与未覆盖边界；不自动提交或部署（等待用户当次授权）。
