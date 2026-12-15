---
name: "superpowers"
description: "Use when the user explicitly requests Superpowers workflows or when a task benefits from its planning, debugging, TDD, review, or verification process. Project-specific rules in fastapiadmin-dev take precedence. This is a curated FastapiAdmin adaptation, not the full upstream plugin."
---

# Superpowers（FastapiAdmin 适配版）

本目录是 [obra/superpowers](https://github.com/obra/superpowers) 的精简流程技能包，适配 FastapiAdmin 的命令、目录和验收方式。

## 使用边界

```text
项目规则优先：skills/fastapiadmin-dev/SKILL.md
团队协作规则优先：提交/部署/不可逆动作需先确认
本技能只在用户明确要求 Superpowers，或任务确实需要流程化推进时使用
```

不要安装上游 hooks、插件、自动触发器或 `using-superpowers` 的强制技能执行规则。

## 已引入的核心技能

| 技能 | 适用 |
|---|---|
| [`brainstorming`](./skills/brainstorming/SKILL.md) | 需求澄清、方案比较、设计定稿 |
| [`writing-plans`](./skills/writing-plans/SKILL.md) | 把方案拆成可验证的实施计划 |
| [`executing-plans`](./skills/executing-plans/SKILL.md) | 按计划小步实施、逐步验证 |
| [`test-driven-development`](./skills/test-driven-development/SKILL.md) | 先写失败测试，再修改实现 |
| [`systematic-debugging`](./skills/systematic-debugging/SKILL.md) | 先定位根因，再提出修复 |
| [`requesting-code-review`](./skills/requesting-code-review/SKILL.md) | 提交前请求多维度审查 |
| [`receiving-code-review`](./skills/receiving-code-review/SKILL.md) | 逐项处理并验证审查意见 |
| [`verification-before-completion`](./skills/verification-before-completion/SKILL.md) | 没有最新验证证据，不宣称完成 |
| [`subagent-driven-development`](./skills/subagent-driven-development/SKILL.md) | 将独立任务拆分并交给子 Agent 验证 |

## 项目化命令

```bash
# 后端
cd backend
uv run ruff check app
uv run pytest
uv run pytest tests/test_integration_gencode_pg.py -q   # 需要真实 PostgreSQL 时

# Web
cd frontend/web
pnpm run type-check
pnpm run lint:style-boundary
pnpm run build:prod

# 小程序
cd frontend/app
pnpm run type-check
pnpm run build:mp-weixin
```

## 与项目技能的配合

```text
需求/方案      → brainstorming + fastapiadmin-dev
后端实现       → writing-plans → test-driven-development → fastapi
前端实现       → writing-plans → test-driven-development → element-plus
调试           → systematic-debugging → 对应技术技能
提交前         → requesting-code-review → verification-before-completion
```

详细适配规则见 [`PROJECT-ADAPTATION.md`](./PROJECT-ADAPTATION.md)。

## 来源

```text
仓库：obra/superpowers
提交：522986dabe61efd8bee711a6ffe30df679cf6195
许可：MIT
```
