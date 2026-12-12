# Agno 3.3.3 升级说明

## 版本

```text
2.5.8 → 3.3.3
```

## 代码兼容已完成

- `AgnoFactory` 移除 `reasoning=True`，改为显式 `AI_REASONING_MODEL`
- Workflow HITL 改为 `HumanReview`
- 工具选择评测 fixture 改为真实 `ToolExecution`
- Docker 依赖清单升级到 `agno[opentelemetry]==3.3.3`
- 完整后端测试通过：`890 passed, 159 skipped`

## 生产迁移前必须做

1. 备份业务库与 Agno 表（至少 `agno_sessions`、`agno_runs`、`agno_eval_runs`、`agno_memories`、`agno_knowledge`、`agno_traces`、`agno_spans`）。
2. 停止应用写入；确认没有正在进行的 AI 聊天/Workflow。
3. 在预发库执行：

```bash
cd backend
python -m app.scripts.migrate_agno_v3
```

4. 校验：

```text
agno_runs 行数 = 旧 agno_sessions.runs 的 run 总数
agno_sessions 历史会话仍可读取
聊天历史、知识库、评测记录正常
```

5. 配置了 `VECTOR_DATABASE_URL` 时，还要按 Agno v3 指引执行 PgVector `user_id` 迁移；先备份向量库。

## 不要做

```text
不要直接部署 3.3.3 镜像到未迁移的生产库
不要执行 Agno cleanup_legacy_runs_column(force=True)
不要在迁移前清理旧 runs 列
```

## 新增配置

```env
AI_ENABLE_REASONING = false
AI_REASONING_MODEL =
```

`AI_ENABLE_REASONING=true` 时必须配置 `AI_REASONING_MODEL`，否则跳过推理并记录告警。
