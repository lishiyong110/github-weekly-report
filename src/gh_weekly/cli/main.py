"""CLI 主入口。

所有 Click 命令在此定义。每个命令是同步函数，内部通过 asyncio.run()
调用异步实现。这是 FastAPI CLI 使用的标准模式。
"""

from __future__ import annotations

import asyncio
import sys

import click

from gh_weekly import __version__
from gh_weekly.cli.config_cmd import config_group


@click.group(invoke_without_command=True)
@click.option("--version", is_flag=True, help="显示版本号")
@click.pass_context
def main(ctx: click.Context, version: bool) -> None:
    """GitHub 周报工具 —— 每周总结你在 GitHub 上贡献过的项目的进展。"""
    if version:
        click.echo(f"gh-weekly {__version__}")
        ctx.exit()

    if ctx.invoked_subcommand is None:
        # 默认执行 generate 命令
        asyncio.run(_generate(
            since=None,
            until=None,
            detail=None,
            output_path=None,
            no_ai=False,
            strict=False,
        ))
        # _generate 内部处理退出码


@main.command("generate")
@click.option(
    "--since",
    default=None,
    help="起始日期 (YYYY-MM-DD)，默认 7 天前",
)
@click.option(
    "--until",
    default=None,
    help="结束日期 (YYYY-MM-DD)，默认今天",
)
@click.option(
    "--detail",
    type=click.Choice(["simple", "standard", "detailed"]),
    default=None,
    help="报告粒度，默认 detailed",
)
@click.option(
    "-o", "--output",
    "output_path",
    type=click.Path(),
    default=None,
    help="输出文件路径（覆盖默认的 gh-weekly-YYYY-MM-DD.md）",
)
@click.option(
    "--no-ai",
    is_flag=True,
    help="跳过 AI 摘要",
)
@click.option(
    "--strict",
    is_flag=True,
    help="遇到任何错误立即退出（默认容错模式）",
)
def generate_cmd(
    since: str | None,
    until: str | None,
    detail: str | None,
    output_path: str | None,
    no_ai: bool,
    strict: bool,
) -> None:
    """生成周报。"""
    asyncio.run(_generate(
        since=since,
        until=until,
        detail=detail,
        output_path=output_path,
        no_ai=no_ai,
        strict=strict,
    ))


async def _generate(
    since: str | None,
    until: str | None,
    detail: str | None,
    output_path: str | None,
    no_ai: bool,
    strict: bool,
) -> None:
    """generate 命令的异步实现。"""
    from gh_weekly.core.report import generate_report

    exit_code = await generate_report(
        since=since,
        until=until,
        detail=detail,
        output_path=output_path,
        no_ai=no_ai,
        strict=strict,
    )
    sys.exit(exit_code)


main.add_command(config_group)
