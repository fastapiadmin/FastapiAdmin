import json
import os
from typing import Annotated

import typer
import uvicorn
from alembic import command
from alembic.config import Config
from typer.main import Typer

from app.common.enums import EnvironmentEnum

fastapiadmin_cli: Typer = typer.Typer()
alembic_cfg: Config = Config(file_="alembic.ini")


@fastapiadmin_cli.command(
    name="run",
    help="启动 FastapiAdmin 服务, 运行 python(或uv run) main.py run --env=dev 不加参数默认 dev 环境",
)
def run(
    env: Annotated[EnvironmentEnum | None, typer.Option("--env", help="运行环境 (dev, prod)；不传读取 ENVIRONMENT")] = None,
) -> None:
    """按指定环境加载配置并启动 Uvicorn（dev 环境 DEBUG=True 自动开启 reload）。

    参数:
    - env (EnvironmentEnum): 运行环境，对应 `--env`。

    返回:
    - None
    """
    selected_env = env or EnvironmentEnum(os.getenv("ENVIRONMENT", EnvironmentEnum.DEV.value))
    os.environ["ENVIRONMENT"] = selected_env.value

    from app.utils.banner import worship
    typer.secho(message=f"{worship()}", fg=typer.colors.GREEN)
    from app.config.setting import settings

    uvicorn.run(
        app="app:create_app",
        factory=True,
        host=settings.SERVER_HOST,
        port=settings.SERVER_PORT,
        reload=settings.DEBUG,
        workers=settings.WORKERS,
        root_path=settings.ROOT_PATH,
        log_config=None,
        timeout_graceful_shutdown=5,
    )


@fastapiadmin_cli.command(
    name="revision",
    help="生成新的 Alembic 迁移脚本, 运行 python(或uv run) main.py revision --env=dev",
)
def revision(
    env: Annotated[EnvironmentEnum, typer.Option("--env", help="运行环境 (dev, prod)")] = EnvironmentEnum.DEV,
    message: Annotated[str, typer.Option("--message", "-m", help="迁移说明（进入迁移文件名 slug）")] = "迁移脚本",
) -> None:
    """使用 Alembic 自动生成迁移脚本（autogenerate）。

    参数:
    - env (EnvironmentEnum): 运行环境，用于加载对应数据库模型元数据。
    - message (str): 迁移说明，写入迁移文件 message 与文件名 slug。

    返回:
    - None
    """
    os.environ["ENVIRONMENT"] = env.value
    command.revision(config=alembic_cfg, autogenerate=True, message=message)
    typer.echo(message="迁移脚本已生成")


@fastapiadmin_cli.command(
    name="upgrade",
    help="应用最新的 Alembic 迁移, 运行 python(或uv run) main.py upgrade --env=dev",
)
def upgrade(
    env: Annotated[EnvironmentEnum, typer.Option("--env", help="运行环境 (dev, prod)")] = EnvironmentEnum.DEV,
) -> None:
    """将数据库升级到 Alembic 最新版本（head）。

    参数:
    - env (EnvironmentEnum): 运行环境。

    返回:
    - None
    """
    os.environ["ENVIRONMENT"] = env.value
    command.upgrade(config=alembic_cfg, revision="head")
    typer.echo(message="所有迁移已应用。")


@fastapiadmin_cli.command(
    name="dbos-cleanup",
    help="清理超过保留期的 DBOS 已完成 workflow；默认按 DBOS_HISTORY_RETENTION_DAYS 执行",
)
def dbos_cleanup(
    env: Annotated[EnvironmentEnum, typer.Option("--env", help="运行环境 (dev, prod)")] = EnvironmentEnum.DEV,
    days: Annotated[int | None, typer.Option("--days", help="保留天数；不传读取配置")] = None,
    batch_size: Annotated[int | None, typer.Option("--batch-size", help="每批删除数量；不传读取配置")] = None,
    dry_run: Annotated[bool, typer.Option("--dry-run", help="只统计，不删除")] = False,
) -> None:
    """执行 DBOS 系统库历史清理。"""
    os.environ["ENVIRONMENT"] = env.value
    from app.core.dbos import start_dbos, stop_dbos
    from app.core.dbos_history import cleanup_dbos_history

    start_dbos()
    try:
        result = cleanup_dbos_history(retention_days=days, batch_size=batch_size, dry_run=dry_run)
    finally:
        stop_dbos()
    typer.echo(json.dumps(result, ensure_ascii=False, indent=2))


@fastapiadmin_cli.command(
    name="dbos-versions",
    help="查看 DBOS 应用版本；可用 --promote 显式提升一个版本",
)
def dbos_versions(
    env: Annotated[EnvironmentEnum, typer.Option("--env", help="运行环境 (dev, prod)")] = EnvironmentEnum.DEV,
    promote: Annotated[str | None, typer.Option("--promote", help="提升为最新版本的版本名")] = None,
) -> None:
    """查看 DBOS 应用版本，或显式提升指定版本。"""
    os.environ["ENVIRONMENT"] = env.value
    from app.core.dbos import start_dbos, stop_dbos

    start_dbos()
    try:
        from dbos import DBOS

        if promote:
            DBOS.set_latest_application_version(promote)
        latest = DBOS.get_latest_application_version()
        versions = DBOS.list_application_versions()
        def _row(value):
            if isinstance(value, dict):
                return {
                    "name": value.get("version_name"),
                    "application": value.get("application_name"),
                    "timestamp": value.get("version_timestamp"),
                    "created_at": value.get("created_at"),
                }
            return {
                "name": getattr(value, "version_name", None),
                "application": getattr(value, "application_name", None),
                "timestamp": getattr(value, "version_timestamp", None),
                "created_at": getattr(value, "created_at", None),
            }
        typer.echo(
            json.dumps(
                {
                    "latest": _row(latest),
                    "versions": [_row(version) for version in versions],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    finally:
        stop_dbos()



@fastapiadmin_cli.command(
    name="eval-gate",
    help="运行 AI 评测基线（Agno Eval Suite）并按通过率门禁退出；uv run main.py eval-gate --env=dev",
)
def eval_gate(
    env: Annotated[EnvironmentEnum, typer.Option("--env", help="运行环境 (dev, prod)")] = EnvironmentEnum.DEV,
    username: Annotated[str, typer.Option("--username", help="执行评测的用户，决定模型配置与 Agent 上下文")] = "super",
    team_code: Annotated[str, typer.Option("--team-code", help="用指定 Team 运行；不传用默认助手")] = "",
    min_pass_rate: Annotated[float, typer.Option("--min-pass-rate", help="门禁通过率阈值")] = 0.8,
    limit: Annotated[int, typer.Option("--limit", help="只跑前 N 条用例；0 表示全部")] = 0,
) -> None:
    """运行固定基线用例，通过率低于阈值时以非零退出码结束。"""
    import asyncio

    os.environ["ENVIRONMENT"] = env.value

    from app.modules.task.ai.chat.eval_gate import run_gate_cli

    code = asyncio.run(
        run_gate_cli(
            username=username,
            team_code=team_code,
            min_pass_rate=min_pass_rate,
            limit=limit,
        )
    )
    raise typer.Exit(code=code)


if __name__ == "__main__":
    fastapiadmin_cli()
