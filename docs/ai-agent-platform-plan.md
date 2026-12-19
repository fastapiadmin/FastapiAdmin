# FastapiAdmin AI 智能体平台规划

> 实现状态（2026-12-19）：Phase 0 / Phase 1 已完成；Phase 2 的规划与反思已落地；Phase 3 的 `ai_team.run` 编排节点与 `ai_team_scheduled.run` 定时节点已落地；Phase 4 的 MCP 只读、工具级 RBAC、审计与统计已完成，写工具支持 `confirm_tools` 人工确认；Phase 5 的 HITL → 系统工单桥接已完成；AI 评测基线见 `docs/ai-eval-baseline.md`。P0-3 受控数据分析的 `query_metric` 白名单指标 MVP 已接入（4 个指标）。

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

## 二、菜单现状

「任务管理」下当前实际菜单：

```text
任务管理
├─ 智能体        /task/ai/agent
├─ 智能团队      /task/ai/team
├─ 技能          /task/ai/skill
├─ MCP 服务      /task/ai/mcp
├─ 流程编排
└─ 定时任务
```

四个 AI 页面分别对应独立路由页，共用同一套管理组件与 CRUD 骨架：

```text
frontend/web/src/views/module_task/ai/agent/index.vue
frontend/web/src/views/module_task/ai/team/index.vue
frontend/web/src/views/module_task/ai/skill/index.vue
frontend/web/src/views/module_task/ai/mcp/index.vue
frontend/web/src/views/module_task/ai/agent/components/AiManagementView.vue
```

页面统一使用：

```text
FaTablePage / FaSearchBar / FaTableHeaderLeft / FaTable / FaDialog / FaForm
useTable / useTableSelection
```

权限编码：

```text
module_task:ai:agent:query / create / update / delete
module_task:ai:team:query / create / update / delete / run
module_task:ai:skill:query / create / update / delete
module_task:ai:mcp:query / create / update / delete
```

菜单迁移：

```text
e8f9a0b1c2d3  # 拆分四个 AI 菜单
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
查询 / 新建 / 编辑 / 删除 / 批量删除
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
传输方式：stdio / sse / streamable-http
命令或 URL
工具白名单
工具权限映射（工具 → 系统权限）
超时
状态
```

操作：

```text
查询 / 新建 / 编辑 / 删除 / 连通性测试 / 工具发现 / 调用统计
```

安全约束：

- 第一版只允许只读工具。
- stdio 命令必须白名单，禁止任意 shell。
- 每个 MCP 工具仍要映射到系统权限。
- MCP 调用必须进入现有工具审计。

### 4. 运行记录（规划，尚未独立建页）

当前可用入口是聊天页「轨迹」和操作日志；统一运行记录页尚未实现。

规划展示：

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
llm_config JSON
tool_keys JSON
skill_codes JSON
mcp_server_codes JSON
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
description
mode（coordinate/route/broadcast/tasks）
member_codes JSON
instructions
dept_id
max_iterations
enable_planning
enable_reflection
max_reflections
status
created/updated/deleted
```

### 3. ai_skill_definition

```text
id / uuid
name / code
description
instructions（作为 Agno Skill 指令）
status
created/updated/deleted
```

当前通过 `DbSkillLoader` 适配为 Agno Skill；SKILL.md 的 scripts/references 尚未接入。

### 4. ai_mcp_server

```text
id / uuid
name / code
transport（stdio/sse/streamable-http）
command / url
allowed_tools JSON
tool_permissions JSON（工具 → 系统权限）
timeout_seconds
status
created/updated/deleted
```

### 5. 暂未建表：运行记录

`ai_run_record` 仍是规划项。当前运行记录主要落在：

```text
Agno sessions
Agno traces
OperationLog
task_orchestration_run
调度执行记录
```

说明：

- 不复制 Agno 的 messages/runs；Agno session 仍是原始对话源。
- 运行轨迹通过 `agno_traces` / `agno_spans` 查询。
- 任务规划步骤暂未单独建表。

## 五、运行时现状

实际实现：

```text
app/modules/task/ai/management/
  ├─ model.py         # Agent / Team / Skill / MCP 定义
  ├─ service.py       # CRUD + TeamRuntime + MCP 过滤/测试/统计
  ├─ skill_loader.py   # DB → Agno Skills
  ├─ context.py        # 流程编排当前用户上下文
  ├─ auth.py           # 定时任务执行人 Auth
  └─ worker.py         # 同步调度器 → 主事件循环桥接
```

核心运行流程：

```text
TeamService.run(code)
  → 读取团队/成员/技能/MCP
  → 技能：DbSkillLoader → Agno Skills
  → 工具：现有只读工具 + 权限过滤
  → MCP：MCPTools + 工具白名单 + 工具级权限
  → Agno Team
  → 可选 tasks 规划
  → 可选 AgentAsJudgeEval 反思
```

约束：

- 运行时从 `AuthSchema` 取用户和权限。
- 工具白名单与用户权限取交集。
- 部门范围在工具层继续使用现有 `Permission`，不由 Agno 负责。
- 团队模式默认 `coordinate`，只有显式开启才用 `tasks`。
- 反思默认关闭，开启后最多 2~3 轮。
- 定时任务必须显式指定执行人，不默认超级管理员。
- 流程编排通过 `ai_team.run` 异步 handler；定时任务通过 `ai_team_scheduled.run` 主循环桥接。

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
已实现 AI 节点：
  ai.team.run
待实现：
  ai.workflow.run
```

### 定时任务

```text
现有 APScheduler 仍是调度主引擎
已实现内置 handler：
  ai_team_scheduled.run
```

不启用 Agno Scheduler。

## 七、分期计划与状态

### Phase 0：基础与菜单 —— 已完成

- 数据模型与迁移。
- 「智能体 / 智能团队 / 技能 / MCP 服务」四个独立菜单和页面。
- 统一复用系统 CRUD 页面骨架。

### Phase 1：智能体 + 智能团队 —— 已完成

- Agent/Team CRUD。
- 按部门及子部门自动组装成员。
- 运行时按当前用户 `AuthSchema` 过滤工具。
- 运行结果可进入 Agno session / trace。

### Phase 2：任务规划 + 反思 —— 已完成核心能力

- `TeamMode.tasks` 可配置。
- AgentAsJudgeEval 反思，支持最大轮次与失败降级。
- 运行记录独立页尚未实现，当前由 trace / 操作日志承载。

### Phase 3：编排/定时任务串联 —— 部分完成

- `run_graph` 支持 async handler。
- `ai.team.run` 流程编排节点已实现。
- `ai_team_scheduled.run` 定时任务节点已实现，显式指定执行人。
- `ai.workflow.run` 仍待实现。

### Phase 4：MCP —— 已完成只读闭环

- `mcp` 依赖与兼容版本固定。
- MCP Server 注册 / 测试 / 工具发现。
- 工具白名单 + 工具级 RBAC。
- 工具调用审计与调用统计。
- MCP 写工具人工确认：`confirm_tools` 内的工具走 Agno `requires_confirmation_tools`，暂停后生成系统工单，确认后重建能力继续运行。

### Phase 5：HITL 与运营 —— HITL 工单桥接已完成（2026-12-19）

- Agno 暂停（写工具确认 / 运维跟进 / Workflow `requires_confirmation`）→ 系统工单 `sys_ticket`（`description = ai-hitl:<kind>:<run_id>`）→ 工单详情确认 / 拒绝 → Agno 恢复。
- 确认接口：`POST /task/ai/chat/hitl/tickets/{ticket_id}/decision`（`{"approved": true|false}`）。
- 统一运行记录页面。
- 验收：AI 暂停 → 工单 → 审批 → 恢复。

### P0-3：受控 AI 数据分析 —— 白名单指标 MVP（2026-12-19）

- 工具：`query_metric(metric, days=7)`。只读工具，需要 `module_task:ai:chat:query` 才会注册进 `build_readonly_tools`。
- 语义层：`backend/app/modules/task/ai/tools/metrics.py`。模型只能选指标编码 + 统计窗口，不能拼 SQL，也不能指定任意表/列。
- Agno 工具描述只列注册时有权查看的指标。每次调用（含列清单）重新加载用户授权，取注册范围与当前权限的交集；撤权后旧连接不能继续取数。审计区分成功（200）、拒绝（403）和执行失败（500）。
- 聚合通过业务 Service 取数，只返回统计值。用户与工单沿用数据范围和软删除过滤；在线概览和任务日志为系统级统计。任务日志用一条分组查询统计六种状态，缺少的状态补零。
- 用户概况保留可见范围内的总数。只有允许 `status`、`created_time` 时才分别查询并返回启停数量、窗口新增数；未授权字段省略，不视为零。窗口截止于当前 UTC 时间。

| 指标 | 所需权限 | 内容 |
| --- | --- | --- |
| `ticket_status` | `module_system:ticket:query` | 工单状态分布（待处理 / 处理中 / 已完成 / 已关闭） |
| `user_summary` | `module_system:user:query` | 用户总数、启用 / 停用、窗口内新增 |
| `login_overview` | `module_monitor:online:query` | 在线与登录概览（系统级，无 data_scope 维度） |
| `job_status` | `module_task:cronjob:job:query` | 任务执行日志状态分布 |

- `days` 为统计窗口（1~90，默认 7）；`metric` 传空字符串返回当前用户可用的指标清单。

## 八、明确不做

```text
不用 Agno Scheduler 替换 APScheduler
不用 Agno Workflow 重写 task_orchestration 画布
不引入 LangChain/LangGraph
不允许 MCP 任意命令/任意工具
不默认开启全局任务规划和反思
不让 AI 绕过 Permission / data_scope
```

## 九、当前下一步

```text
1. ai.workflow.run 编排节点
2. 技能 scripts/references
3. 统一运行记录页面
```
