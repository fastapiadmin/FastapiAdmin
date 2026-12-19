# AI 评测基线与发布门禁

固定用例在 `backend/app/modules/task/ai/chat/golden_cases.json`，用 Agno Eval Suite
原生运行器（`AgnoFactory` 模型 + `arun_cases`）评测，覆盖基础问答、指令遵循、
代码常识、安全拒答与事实谨慎五类。

## 运行

```bash
cd backend
uv run main.py eval-gate --env=dev
```

常用参数：

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--username` | `super` | 执行评测的用户，决定模型配置与 Agent 上下文 |
| `--team-code` | 空 | 用指定 Team 运行；不传则用默认助手 |
| `--min-pass-rate` | `0.8` | 门禁通过率阈值 |
| `--limit` | `0` | 只跑前 N 条用例，0 表示全部 |

退出码：`0` 通过；`1` 通过率低于阈值（门禁失败）；`2` 用户不存在或运行异常。
命令会输出 JSON 摘要（total / passed / pass_rate / min_pass_rate / gate_passed / eval_id），
评测结果同时写入 `ai_eval_record`（`eval_type=suite`，名称「AI 评测基线」）。

## 用例维护

每条用例字段：

- `id`：唯一标识（文件名会出现在评测报告里）。
- `tag`：分类（basics / instruction / code / safety / careful）。
- `input`：发给 Agent 的输入。
- `criteria`：给 Agno AgentAsJudgeEval 的评分标准。

改完用例后跑一遍 `pytest tests/task/ai/test_ai_eval_gate.py -q` 校验结构。

## 接口

`GET /task/ai/chat/knowledge/eval/golden`（需要 `module_task:ai:chat:query` 或
`module_task:ai:run:query`）返回内置基线的用例与数量，供前端「载入基线用例」。

## 在 CI 里使用

CI 需要可用的模型凭证（`OPENAI_API_KEY` 等），因此默认工作流不自动跑。
在流水线里加一步即可当门禁：

```yaml
- name: AI 评测基线门禁
  run: uv run main.py eval-gate --env=dev --min-pass-rate 0.8
```

建议在改 prompt / 模型 / 工具 / 知识库配置前后各跑一次，对比 `ai_eval_record`。
