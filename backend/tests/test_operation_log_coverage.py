"""审计覆盖回归：所有写接口所在控制器必须使用 OperationLogRoute。"""

from pathlib import Path
import re

BACKEND = Path(__file__).resolve().parents[1]


def test_all_write_controllers_use_operation_log_route() -> None:
    missing: list[str] = []
    candidates = sorted(
        path
        for path in (BACKEND / "app" / "modules").rglob("*.py")
        if path.name == "controller.py" or path.name.endswith("_router.py")
    )
    for path in candidates:
        text = path.read_text(encoding="utf-8")
        if not re.search(r"@\w+\.(post|put|patch|delete)\(", text):
            continue
        if "OperationLogRoute" not in text:
            missing.append(str(path.relative_to(BACKEND)))
    assert not missing, f"写接口控制器缺少 OperationLogRoute: {missing}"
