# Query Metric Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 按方案 A 保留授权范围的总数，只计算有列权限的统计。

**Architecture:** Agno 负责函数调用，业务 Service 负责授权取数。工具注册与执行共用指标清单，审计按结果分类。

**Tech Stack:** Python 3.12, Agno, SQLAlchemy, pytest, SQLite

**Spec:** [平台规划 P0-3](../../ai-agent-platform-plan.md) + 方案 A。

## Global Constraints
不改角色、数据库结构或凭据；不联网调用模型、不提交部署。所有路径相对 backend/。

## Review Focus
- 空列集仅返回 total；未配置保持原值。
- 单列授权不推断其他列；拒绝查询未授权列。
- 软删除和超出时间窗的任务不计数。
- 权限撤销后旧工具不能继续查询。
- 返回 error 不得写为成功。

### Task 1: 聚合与列权限
- [ ] tests/task/ai/test_ai_metrics.py 用内存库覆盖 `assert result['total'] == 1`、`assert 'enabled' not in result`，检查 SQL 无禁用列；任务日志断言 `assert len(job_selects) == 1`。运行 `.venv/bin/python -m pytest tests/task/ai/test_ai_metrics.py -q` 验红。
- [ ] app/modules/system/user/service.py 增加 `async def summary_counts(self, since: datetime) -> dict[str, int]`，按 `_allowed_user_columns` 允许 status、created_time 分别取数；app/modules/task/cronjob/job/service.py 增加 `async def status_counts(self, since: datetime) -> dict[int, int]`，在同模块 crud.py 按现有条件分组。工单已关闭计数走 app/modules/system/ticket/service.py。app/modules/task/ai/tools/metrics.py 仅调用服务，保持六态补零。复跑验绿。

### Task 2: Agno 与审计
- [ ] tests/task/ai/test_ai_metrics.py 验证 `assert 'job_status' not in function.description`（仅用户权限），撤权返回错误；tests/task/ai/test_ai_readonly_tools.py 验证 `assert codes == [200, 403, 500]`。运行 `.venv/bin/python -m pytest tests/task/ai -q` 验红。
- [ ] app/modules/task/ai/tools/registry.py 按 available_metrics 生成 query_metric 描述，执行时再鉴权；app/modules/task/ai/tools/audit.py 将拒绝和执行异常区别记录，隐藏内部异常。复跑验绿。
- [ ] 更新平台规划；运行 `.venv/bin/python -m pytest -q`、改动文件 Ruff 与 `git diff --check`，记录退出码与跳过项。
