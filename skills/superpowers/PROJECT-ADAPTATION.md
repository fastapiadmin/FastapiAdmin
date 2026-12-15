# Superpowers 的 FastapiAdmin 适配说明

## 保留的流程

保留 Superpowers 的核心工作方式：

```text
先澄清需求
→ 先设计方案
→ 先写计划
→ 小步实现
→ 先失败测试再修复
→ 独立审查
→ 有证据再宣布完成
```

## 不引入的部分

```text
上游 hooks
上游自动触发/插件安装
using-superpowers 的强制技能调用规则
通用 Git worktree/合并流程
与项目已有工作准则重复的流程
```

这些部分会覆盖或干扰 FastapiAdmin 现有的技能目录、提交规范和部署确认机制。

## 项目命令映射

上游的通用示例命令不能直接用于本项目，统一使用：

项目实际命令：

```bash
cd backend
uv run ruff check app
uv run pytest

cd frontend/web
pnpm run type-check
pnpm run lint:style-boundary
pnpm run build:prod

cd frontend/app
pnpm run type-check
pnpm run build:mp-weixin
```

## 失败与证据

完成代码、测试或部署声明前，必须重新运行对应命令并检查输出。不能以：

```text
“应该可以”
“之前的测试通过”
“类型检查通过就代表构建通过”
```

代替验证。

## 决策规则

```text
根因优先于修复
最小可回滚改动优先于大范围重构
项目规则优先于通用方法论
用户明确要求优先于技能建议
```
