# 第三方技能来源与许可

本目录只收录与本仓库直接相关、且可以独立开关的第三方技能。项目自有约定仍以
`fastapiadmin-dev`、`fastapi`、`element-plus` 为准；第三方技能用于补充测试和
安全审计视角，不替代项目规范。

| 本地技能 | 上游仓库 | 上游提交 | 许可 | 采用理由 |
|---|---|---|---|---|
| `webapp-testing` | [anthropics/skills](https://github.com/anthropics/skills) | `c82f95bc9d46711013adb11f692bcd915f559ce0` | Apache-2.0 | 使用 Playwright 验证真实前端页面、截图、控制台和交互，补齐现有全栈技能没有覆盖的浏览器验证流程 |
| `security-and-hardening` | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | `57d90c8b288b6d87787e6451f24af6e095ef4488` | MIT | 提供认证、权限、上传、SSRF、依赖供应链和 LLM 输入边界的安全检查清单，适合 FastapiAdmin 的登录/RBAC/AI 场景 |
| `frontend-design` | [anthropics/skills](https://github.com/anthropics/skills) | 未记录（从本地 WorkBuddy 副本迁入） | Apache-2.0（`frontend-design/LICENSE.txt`） | 提供高质量前端界面设计与实现的美学指引 |
| `skill-creator` | [anthropics/skills](https://github.com/anthropics/skills) | 未记录（从本地 WorkBuddy 副本迁入） | Apache-2.0（`skill-creator/LICENSE.txt`） | 提供创建与更新 Agent Skill 的流程和脚本 |

## 依赖说明

`webapp-testing` 的自动化脚本使用 Python Playwright。项目默认依赖中没有加入
Playwright，避免把浏览器驱动和下载体积带入生产镜像；需要在本地/CI 做浏览器验证时，
按该技能说明单独安装：

```bash
cd backend
uv run --with playwright playwright install chromium
uv run --with playwright python your_playwright_script.py
```

## 没有整套引入的候选

- `obra/superpowers`：完整方法论和 hooks 未整套引入；已引入 9 个核心流程技能
  到 `skills/<name>/`（索引见 `skills/superpowers/SKILL.md`），并通过
  `PROJECT-ADAPTATION.md` 适配项目命令和规则。
- `mattpocock/skills`：只引入四个技能（`skills/<name>/`，索引见
  `skills/mattpocock/SKILL.md`），TDD/调试/审查继续由 Superpowers 覆盖；
  不引入整套 40 个技能和插件安装器。
- `addyosmani/agent-skills`：其余工程技能与本项目约定重叠，当前只引入
  `security-and-hardening`。
- `cloudflare/security-audit-skill`：适合专门的完整安全审计，但体积较大且需要
  多 Agent/显式授权，暂不作为默认技能。
- `Leonxlnx/taste-skill`：项目已有设计 Token 和 `fastapiadmin-dev` 的 UI 规范，
  整套引入容易产生设计口径冲突。
- `vercel-labs/agent-skills`：主要面向 Vercel/Next.js 部署模型，与 FastAPI +
  Vue3 + UniApp 技术栈不匹配。
