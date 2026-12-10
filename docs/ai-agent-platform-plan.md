# FastapiAdmin AI 智能体平台规划

> 目标：把 Agno 的 Agent / Team / Workflow / Memory / Tracing 能力，接到 FastapiAdmin 已有的部门、权限、流程编排和定时任务体系里，形成可配置、可审计、可运营的 AI 能力，而不是再造一套业务平台。

## 一、总体定位

```text
FastapiAdmin
  ├─ 组织主数据：sys_dept / sys_user / sys_role
  ├─ 权限与数据范围：Permission / data_scope
  ├─ 业务编排：task_orchestration
  ├─ 调度：APScheduler
  ├─ 审计/工单：OperationLog / sys_ticket
  └─ AI 执行层
       ├─ Agno Team：部门/角色协作
       ├─ Agno Workflow：AI 步骤流水线
       ├─ Agno Memory：跨会话记忆
       ├─ Agno Knowledge：pgvector 知识库
       └─ Agno Tracing：运行轨迹
```

原则：

1. 系统部门、权限、流程编排、调度仍是主数据/主引擎。
2. Agno 只做 AI 执行内核，不成为第四套调度或流程平台。
3. 不引入 LangChain / LangGraph 双栈。
4. 所有 AI 工具调用仍经过现有权限、审计、HITL。
5. 新页面必须复用系统现有 `FaTable` / `FaForm` / `FaDrawer` / 权限指令。

## 二、菜单规划

现有「任务管理」下已有：

```text
AI 智能助手（隐藏快速入口）
AI 会话记录
流程编排
定时任务
```

新增一级业务菜单「AI 智能体中心」，挂在「任务管理」下：

```text
任务管理
├─ AI 智能助手（隐藏）
├─ AI 会话记录
├─ AI 智能体中心
│  ├─ 智能体
│  ├─ 智能团队
│  ├─ MCP 服务
│  └─ 运行记录
├─ 流程编排
└─ 定时任务
```

权限编码：

```text
module_task:ai:agent:query / create / update / delete
module_task:ai:team:query / create / update / delete / run
module_task:ai:mcp:query / create / update / delete / test
module_task:ai:run:query
```

菜单实现方式：

- 新增 Alembic 菜单迁移，使用 `sys_menu`，父级为现有 `Task` 菜单。
- 按钮权限挂到对应页面下。
- 角色授权仍走现有角色权限抽屉。
- 页面组件放在：

```text
frontend/web/src/views/module_task/ai/agent/index.vue
frontend/web/src/views/module_task/ai/team/index.vue
frontend/web/src/views/module_task/ai/mcp/index.vue
frontend/web/src/views/module_task/ai/run/index.vue
```

## 三、页面设计

### 1. 智能体

用于定义可复用的 Agent。

字段：

```text
名称 / 编码
角色说明
指令
模型配置（留空使用系统默认）
工具白名单（来自现有工具注册表）
知识库可见性
所属部门（可空）
状态
```

操作：

```text
查询 / 新建 / 编辑 / 删除 / 测试对话
```

约束：

- 工具列表必须从后端注册表读取，不能手填任意模块路径。
- 部门为空表示全局智能体。
- 智能体不能直接绕过用户权限；运行时仍用当前用户 `AuthSchema`。

### 2. 智能团队

用于组合多个智能体。

字段：

```text
名称 / 编码
协作模式：coordinate / route / broadcast / tasks
成员智能体
所属部门
最大迭代次数
任务规划开关
反思开关 + 最大反思次数
状态
```

操作：

```text
查询 / 新建 / 编辑 / 删除 / 运行
```

团队运行默认绑定：

```text
team_id = dept:{dept_id}:{team_code}
user_id = 当前用户
session_id = 独立运行会话
```

### 3. MCP 服务

用于登记外部 MCP Server。

字段：

```text
名称 / 编码
传输方式：stdio / sse / streamable_http
命令或 URL
允许的工具白名单
超时
状态
```

操作：

```text
查询 / 新建 / 编辑 / 删除 / 连通性测试 / 工具发现
```

安全约束：

- 第一版只允许只读工具。
- stdio 命令必须白名单，禁止任意 shell。
- 每个 MCP 工具仍要映射到系统权限。
- MCP 调用必须进入现有工具审计。

### 4. 运行记录

统一展示：

```text
运行类型：chat / team / plan / workflow / scheduler
状态 / 耗时 / token / 工具调用数
输入摘要
错误
Agno trace_id
关联业务编排/定时任务
```

底层复用：

```text
Agno sessions
Agno traces
现有 OperationLog
task_orchestration_run / 调度执行记录
```

## 四、数据模型

### 1. ai_agent_definition

```text
id / uuid
name / code
description
instructions
model_config JSON
tool_keys JSON
visibility（public/admin/roles）
role_ids JSON
dept_id
status
created/updated/deleted
```

### 2. ai_team_definition

```text
id / uuid
name / code
mode
member_agent_ids JSON
dept_id
instructions
max_iterations
enable_planning
enable_reflection
max_reflections
status
```

### 3. ai_mcp_server

```text
id / uuid
name / code
transport
command / url
allowed_tools JSON
timeout_seconds
status
```

### 4. ai_run_record

```text
id / uuid
run_type
team_code / agent_code
session_id
trace_id
status
input_summary
output_summary
metrics JSON
error
started_at / ended_at / duration_ms
created_id
```

说明：

- 不复制 Agno 的 messages/runs；Agno session 仍是原始对话源。
- `ai_run_record` 只做业务索引和筛选。
- 任务规划步骤可先存 `metrics`/`output_summary` 或后续加 `ai_plan_step` 表。

## 五、运行时设计

新增薄适配层：

```text
app/modules/task/ai/runtime/
  ├─ factory.py       # 根据定义构建 Agent/Team
  ├─ team_runtime.py  # 运行团队、任务规划、反思
  ├─ workflow_runtime.py
  ├─ mcp_registry.py  # MCP Server 注册与工具发现
  └─ run_recorder.py  # 运行记录/trace 关联
```

核心接口：

```python
class AiRuntime:
    async def run_team(team_code, message, auth, session_id=None): ...
    async def run_workflow(workflow_code, payload, auth): ...
    async def run_agent(agent_code, message, auth): ...
```

约束：

- 运行时从 `AuthSchema` 取用户和权限。
- 工具白名单与用户权限取交集。
- 部门范围在工具层继续使用现有 `Permission`，不由 Agno 负责。
- 团队模式默认 `coordinate`，只有显式开启才用 `tasks`。
- 反思最多 2 轮，且只对标记为高风险/高质量的团队开启。

## 六、Agno 能力接入方式

### 多智能体

```text
Team.members = [Agent...]
Team.mode = TeamMode.route / coordinate / broadcast / tasks
```

### 任务规划

```text
TeamMode.tasks
max_iterations
```

只对运维排障、巡检、分析类团队开启。

### 反思

```text
运行团队
→ AgentAsJudgeEval 评分
→ 不通过则带理由重跑
→ 最多 max_reflections 次
```

不使用无限循环。

### MCP

```text
agno.tools.mcp.MCPTools
```

第一版只读、白名单、可关闭。

### 工作流 + Agent

```text
现有 task_orchestration 仍是业务编排主引擎
新增 AI 节点：
  ai.team.run
  ai.workflow.run
```

### 定时任务

```text
现有 APScheduler 仍是调度主引擎
新增内置 handler：
  ai.team.run
```

不启用 Agno Scheduler。

## 七、分期计划

### Phase 0：基础与菜单

- 新增规划/数据模型/迁移。
- 新增「AI 智能体中心」菜单和权限。
- 新增 Runtime 抽象，默认不改变现有聊天行为。
- 验收：菜单可见、权限生效、迁移通过、旧功能不回归。

### Phase 1：智能体 + 智能团队

- Agent/Team CRUD API 和页面。
- 团队按部门/角色动态构建。
- 默认提供 1 个通用团队，现有聊天继续兼容。
- 验收：可创建团队并运行；工具/知识权限正确；trace 可查。

### Phase 2：任务规划 + 反思

- `TeamMode.tasks` 可配置。
- 运行记录展示计划步骤。
- 反思评分接入 AgentAsJudgeEval。
- 验收：复杂任务可拆解；反思最多 2 轮；有失败兜底。

### Phase 3：编排/定时任务串联

- `run_graph` 支持 async handler。
- 新增 `ai.team.run` / `ai.workflow.run` handler。
- 定时任务节点可调用 AI 团队。
- 明确服务身份和只读工具。
- 验收：流程图可运行 AI 节点；定时任务执行记录包含输出。

### Phase 4：MCP

- 安装 `mcp` 依赖。
- MCP Server 注册/测试/工具发现。
- 只读 + 白名单 + 审计。
- 验收：一个只读 MCP 工具可被指定团队调用。

### Phase 5：HITL 与运营

- AI Workflow 的 `requires_confirmation` 映射到系统工单/审批。
- 运行记录与 trace/评测历史统一入口。
- 验收：AI 暂停 → 工单 → 审批 → 恢复。

## 八、明确不做

```text
不用 Agno Scheduler 替换 APScheduler
不用 Agno Workflow 重写 task_orchestration 画布
不引入 LangChain/LangGraph
不允许 MCP 任意命令/任意工具
不默认开启全局任务规划和反思
不让 AI 绕过 Permission / data_scope
```

## 九、首个可交付切片

Phase 1 第一刀：

```text
1. ai_agent_definition / ai_team_definition 表与迁移
2. 智能体、智能团队两个页面
3. TeamRuntime：按 code 构建 Team
4. 一个“通用分析团队”种子
5. 运行接口返回 session_id / trace_id
```

这是最小闭环，不触碰现有流程编排和定时任务，但为后续串联留好接口。
