# Matt Pocock 技能的 FastapiAdmin 适配说明

## 保留的流程

```text
需求未澄清时，不直接写代码
需求澄清使用 grill-me / grilling
模块接口设计使用 codebase-design
会话过长或换 Agent 前使用 handoff
```

## 不引入的部分

```text
TDD、diagnosing-bugs、code-review：已由 skills/superpowers/ 覆盖
产品/写作/项目管理类技能：不属于当前项目重点
插件安装器、hooks、自动触发器：不进入项目运行路径
```

## 项目约束

- 需求澄清完成后，仍按 `skills/fastapiadmin-dev/SKILL.md` 和对应技术技能实现。
- 浏览器验证使用 `skills/webapp-testing/`。
- 认证、上传、SSRF、LLM 输入安全使用 `skills/security-and-hardening/`。
- 不在 workflow 中写入非确定性操作；不省略验证直接宣称完成。
- 交接文档只写临时目录，不写入项目、不包含凭据。

## 来源

```text
仓库：mattpocock/skills
提交：4cf254eb8ad1036500595515332f8b3030c25cce
许可：MIT
```
