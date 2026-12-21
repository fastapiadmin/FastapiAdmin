# 项目技能索引

`skills/<name>/SKILL.md` 是技能的唯一入口，采用通用的 Agent Skills 约定（CodeBuddy / WorkBuddy、Trae、Codex、Claude Code、Cursor、GitHub Copilot 等都可读取）。

仓库的统一 AI 入口是根目录 [`AGENTS.md`](../AGENTS.md)：先读它，再按需查本索引。

## 项目技能

| 技能 | 适用 |
|---|---|
| [`fastapiadmin-dev`](./fastapiadmin-dev/SKILL.md) | FastapiAdmin 全栈总入口：工程结构、全栈流程、部署、测试、踩坑 |
| [`element-plus`](./element-plus/SKILL.md) | Element Plus 组件选择、props/slots、Fa 封装、样式门禁与检查点 |
| [`frontend-polish`](./frontend-polish/SKILL.md) | FastapiAdmin Web 页面视觉打磨：token 化间距/字体/颜色、状态与边界数据、深浅主题、可访问性与验收清单 |
| [`fastapi`](./fastapi/SKILL.md) | FastAPI 模块、async SQLAlchemy、权限、迁移、测试与后端约定 |
| [`webapp-testing`](./webapp-testing/SKILL.md) | 第三方：Playwright 浏览器验证、截图、控制台与前端交互测试 |
| [`security-and-hardening`](./security-and-hardening/SKILL.md) | 第三方：认证、权限、输入、上传、SSRF、依赖与 LLM 安全约束 |

## 移动端 frontend/app（uni-app）

| 技能 | 适用 |
|---|---|
| [`alova-api-module`](./alova-api-module/SKILL.md) | 在 `src/api/module_<模块>/<功能>.ts` 新增或修改 Alova 请求模块 |
| [`global-feedback`](./global-feedback/SKILL.md) | 全局反馈：Toast 轻提示、Message 确认弹窗、Loading 加载 |
| [`pinia-store-generator`](./pinia-store-generator/SKILL.md) | 创建 Pinia Store（`src/store/{name}Store.ts`，persistPlugin 自动持久化） |
| [`uni-page-generator`](./uni-page-generator/SKILL.md) | 生成 uni-app 页面（`definePage`、分包、图标与样式） |
| [`vue-composable-creator`](./vue-composable-creator/SKILL.md) | 创建 Vue 3 组合式函数（`src/composables/use{Name}.ts`） |
| [`wot-router-usage`](./wot-router-usage/SKILL.md) | `@wot-ui/router` 路由、守卫、query/params 与 pushTab |

移动端的通用约定见 [`fastapiadmin-dev/references/APP-CONVENTIONS.md`](./fastapiadmin-dev/references/APP-CONVENTIONS.md)。

### 第三方（设计 / 技能创建）

| 技能 | 适用 |
|---|---|
| [`frontend-design`](./frontend-design/SKILL.md) | 第三方：高设计质量的前端界面美学与实现 |
| [`skill-creator`](./skill-creator/SKILL.md) | 第三方：创建 / 更新 Agent Skill 的方法与脚本 |

## Superpowers（流程技能，适配版）

索引：[`superpowers`](./superpowers/SKILL.md)

| 技能 | 适用 |
|---|---|
| [`brainstorming`](./brainstorming/SKILL.md) | 需求澄清、方案比较、设计定稿 |
| [`writing-plans`](./writing-plans/SKILL.md) | 把方案拆成可验证的实施计划 |
| [`executing-plans`](./executing-plans/SKILL.md) | 按计划小步实施、逐步验证 |
| [`test-driven-development`](./test-driven-development/SKILL.md) | 先写失败测试，再修改实现 |
| [`systematic-debugging`](./systematic-debugging/SKILL.md) | 先定位根因，再提出修复 |
| [`requesting-code-review`](./requesting-code-review/SKILL.md) | 提交前请求多维度审查 |
| [`receiving-code-review`](./receiving-code-review/SKILL.md) | 逐项处理并验证审查意见 |
| [`verification-before-completion`](./verification-before-completion/SKILL.md) | 没有最新验证证据，不宣称完成 |
| [`subagent-driven-development`](./subagent-driven-development/SKILL.md) | 将独立任务拆分并交给子 Agent 验证 |

## Matt Pocock（精简适配）

索引：[`mattpocock`](./mattpocock/SKILL.md)

| 技能 | 适用 |
|---|---|
| [`grill-me`](./grill-me/SKILL.md) | 多轮追问，澄清需求和方案 |
| [`grilling`](./grilling/SKILL.md) | `grill-me` 使用的需求追问方法 |
| [`handoff`](./handoff/SKILL.md) | 将当前会话压缩为下一次 Agent 可继续的交接文档 |
| [`codebase-design`](./codebase-design/SKILL.md) | 用深模块和清晰接口设计可测试、可维护的模块 |

技术技能与 `fastapiadmin-dev` 配套使用；项目级红线、启动方式、跨端流程仍以总入口为准。

第三方技能的来源、版本和许可见 [`THIRD_PARTY_NOTICES.md`](./THIRD_PARTY_NOTICES.md)。

## 目录布局

```text
skills/
├─ README.md
├─ THIRD_PARTY_NOTICES.md
└─ <name>/                   # 一个技能一个目录，目录名 = frontmatter name
   ├─ SKILL.md               # YAML frontmatter: name + description
   └─ references/ scripts/ assets/ ...   # 可选资源
```

- 只允许一层：`skills/<name>/SKILL.md`。不要再嵌套 `skills/<group>/skills/<name>/SKILL.md`——编辑器只扫一层。
- `name` 用小写字母、数字、连字符（≤64 字符）；`description` 必填（≤1024 字符）。
- `SKILL.md` 正文按需加载，长内容放 `references/`，可执行的放 `scripts/`，静态资源放 `assets/`。

## 编辑器入口

仓库根为各编辑器的项目级 skills 目录都放了指向 `skills/` 的软链接，同一份技能无需复制：

| 编辑器 | 仓库内项目级入口 | 用户级目录（参考） |
|---|---|---|
| CodeBuddy Code / WorkBuddy | `.codebuddy/skills/` | `~/.codebuddy/skills/` |
| WorkBuddy（独立目录约定） | `.workbuddy/skills/` | `~/.workbuddy/skills/` |
| Trae | `.trae/skills/` | `~/.trae/skills/`（国内版 `~/.trae-cn/skills/`） |
| Codex | `.codex/skills/` | `~/.codex/skills/` |
| Claude Code | `.claude/skills/` | `~/.claude/skills/` |
| Cursor | `.cursor/skills/` | `~/.cursor/skills/` |
| GitHub Copilot | `.github/skills/`、`.agents/skills/` | `~/.copilot/skills/`、`~/.agents/skills/` |

软链接是相对路径 `../skills`。Windows 上需要 `git config core.symlinks true`（并启用开发者模式）才能正确检出；否则请手动把 `skills/` 下需要的技能目录复制到对应编辑器的 skills 目录。

## 校验

```bash
node scripts/validate-skills.mjs
```

检查：一层 `SKILL.md` 布局、frontmatter `name`/`description`、`name` = 目录名且唯一、无嵌套 `SKILL.md`、各编辑器入口软链接指向 `../skills`、根目录 `AGENTS.md` / `CLAUDE.md` 入口存在且指向核心技能。CI 见 `.github/workflows/skill-ci.yml`。
