# Web AI 可靠性 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在普通聊天及审批续跑中落实最新授权、手动检测、同模型安全重试和会话记忆隔离。

**Architecture:** 保留 Agno Team 和成员、业务 Service、现有 Web 配置与会话组件。策略在后端执行，前端只提交选择和展示状态。

**Tech Stack:** Agno 3.3.3、FastAPI、Vue 3、Element Plus、pytest、Vitest。

**Spec:** ../specs/2026-12-19-ai-reliability-design.md

## Global Constraints
仅本地假服务；不外发、不提交、不部署。不改定时任务、移动端。路径以 B=backend/app/modules/task/ai、T=backend/tests/task/ai、W=frontend/web/src/views/module_task/ai/chat 为基准。各项先在 backend 用 `AGNO_TELEMETRY=false .venv/bin/python -m pytest tests/task/ai/<测试文件> -q` 验红，改后同命令验绿。

## Review Focus
- 旧连接角色撤销和管理员代批不能借权。
- 多个待确认动作中一个被撤权时不能部分执行。
- 缺少可选依赖不能阻断普通对话。
- 流开始后出错或取消时不能重放。
- 切换会话、审批及历史请求不能串用记忆设置。

### Task 1: 工具与审批
- [ ] T/test_ai_tool_access.py：撤权、停用、混合要求、管理员代批，断言 `execute.await_count == 0` 或执行者为发起人，审计脱敏且拒绝非成功。跑红。
- [ ] B/tools/{registry,write_tools,audit}.py、B/chat/service.py：执行前用 `load_auth_for_user(user_id: int) -> AuthSchema` 重查并传入业务服务，校验全部要求、MCP 当前可用集合与智能体限制；拒绝状态须落库后再报错。复跑并检查原 HITL 用例。

### Task 2: 配置引导
- [ ] T/test_ai_readiness.py：无配置、无权、仅对话可用；`assert probe.call_count == 0`，无凭据回传。跑红。
- [ ] B/chat/{model_router,schema,service}.py：`GET /readiness`（模型路由相对路径），返回 chat/knowledge/mcp 的 configured/missing/unknown；沿用模型配置权限。复跑。
- [ ] frontend/web/src/api/module_task/ai/chat.ts 与 W/components/FaAiModelConfigPanel.vue 接入状态及现有手动测试；中英文同步，Vitest 断言打开不探测、点击才测试。

### Task 3: 运行可靠性
- [ ] T/test_ai_chat_retry.py：本地模型首请求 429 再成功 `assert calls == 2`，401、输出后失败、工具后失败、取消 `assert calls == 1`；验证停止后可再发。跑红。
- [ ] backend/app/utils/ai_factory.py、B/chat/{service,chat_router}.py：关掉普通聊天叠加重试，首请求临时错误至多同端点重试一次，无法证明安全时不重放；绑定运行取消并关闭流。复跑。

### Task 4: 长期记忆
- [ ] T/test_ai_session_memory.py：新会话禁用、切换恢复、审批、老客户端，断言 `team.update_memory_on_run is False` 且无注入或记忆工具；旧请求继承。跑红。
- [ ] B/chat/{schema,crud,service}.py、B/tools/write_tools.py：创建时持久化 `disable_memory: bool = False`，按归属读取，普通与恢复统一传 `enable_memory=False` 或 `None`。复跑。
- [ ] W/index.vue、frontend/web/src/api/module_task/ai/chat.ts 及中英文词条：新会话选项与历史状态，Vitest 验证刷新和切换不串值。

### Task 5: 集成验收
- [ ] 后端全量 pytest、增量 Ruff，Web `pnpm run type-check`、`pnpm test`、`pnpm build:prod`、样式边界，复核 diff、未跟踪文件及跳过项。独立审查后回归，不同步部署产物。
