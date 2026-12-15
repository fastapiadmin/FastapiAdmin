---
name: "mattpocock"
description: "Use when the user explicitly wants Matt Pocock-style requirement grilling, codebase design, or session handoff. Project-specific rules in fastapiadmin-dev take precedence. This is a curated subset adapted for FastapiAdmin."
---

# Matt Pocock Skills（FastapiAdmin 适配版）

来源：[mattpocock/skills](https://github.com/mattpocock/skills)，MIT 许可。

本目录只引入与现有 Superpowers 流程差异最大的四个技能，避免重复引入 TDD、调试、审查等已有流程。

## 引入技能

| 技能 | 用途 |
|---|---|
| [`grill-me`](./skills/grill-me/SKILL.md) | 多轮追问，澄清需求和方案 |
| [`grilling`](./skills/grilling/SKILL.md) | `grill-me` 使用的需求追问方法 |
| [`handoff`](./skills/handoff/SKILL.md) | 将当前会话压缩为下一次 Agent 可继续的交接文档 |
| [`codebase-design`](./skills/codebase-design/SKILL.md) | 用深模块和清晰接口设计可测试、可维护的模块 |

`grill-me` 需要配合 `grilling` 使用；其余技能可独立使用。

## 使用边界

```text
项目规则优先：skills/fastapiadmin-dev/SKILL.md
Superpowers 的 TDD、调试、审查、验收仍由 skills/superpowers/ 承担
本技能只在需求澄清、模块设计、会话交接时显式调用
```

不引入 Matt Pocock 全套技能、插件安装器、hooks 或自动触发配置。

## 项目化命令

```bash
cd frontend/web && pnpm run type-check && pnpm run lint:style-boundary && pnpm run build:prod
cd backend && uv run ruff check app && uv run pytest
```

详见 [`PROJECT-ADAPTATION.md`](./PROJECT-ADAPTATION.md)。
