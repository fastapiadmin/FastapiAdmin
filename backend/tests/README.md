# backend/tests 目录约定

单元测试按被测代码的模块路径镜像组织，目录结构与 `app/` 对应：

| 目录 | 对应代码 |
| --- | --- |
| `tests/task/ai/` | `app/modules/task/ai/` |
| `tests/task/cronjob/` | `app/modules/task/cronjob/` |
| `tests/system/auth/` | `app/modules/system/auth/` |
| `tests/system/user/` | `app/modules/system/user/` |
| `tests/monitor/cache/` | `app/modules/monitor/cache/` |
| `tests/generator/gencode/` | `app/modules/generator/gencode/` |
| `tests/core/` | `app/core/` |
| `tests/utils/` | `app/utils/` |
| `tests/common/` | `app/common/` 与 `app/modules/common/` |
| `tests/config/` | `app/config/` |
| `tests/scripts/` | `app/scripts/` |

- `tests/test_integration_*` 留在根目录：它们需要真实 PostgreSQL / Redis（`RUN_INTEGRATION=1`），CI 直接按路径引用。
- 根目录其余 `test_*.py` 是跨模块的守卫/契约测试（权限矩阵、迁移、审计覆盖等）。
- `tests/conftest.py` 必须留在根目录：它在 import 应用前设置 `TESTING` / SQLite 临时库并把 `backend/` 加入 `sys.path`，子目录测试会自动继承这些 fixture。
- 文件名必须全局唯一（`tests/` 下没有 `__init__.py`，pytest 用 prepend 模式按文件名导入模块）。
- 只跑某个模块的测试：

  ```bash
  .venv/bin/python -m pytest tests/task/ai -q
  ```

- 改动共享基础（core / conftest / 模型基类）或提交前再跑全量：

  ```bash
  .venv/bin/python -m pytest -q
  ```
