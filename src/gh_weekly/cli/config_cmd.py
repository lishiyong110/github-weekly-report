"""config 子命令组。

管理配置文件和仓库清单。
"""

from __future__ import annotations

import asyncio
import sys

import click
import httpx

from gh_weekly.config.manager import ConfigManager
from gh_weekly.config.model import DetailLevel


@click.group("config")
def config_group() -> None:
    """管理配置和仓库清单。"""


@config_group.command("show")
def config_show() -> None:
    """查看完整配置。"""
    asyncio.run(_show())


@config_group.command("list")
def config_list() -> None:
    """列出仓库清单。"""
    asyncio.run(_list())


@config_group.command("add")
@click.argument("repo")
def config_add(repo: str) -> None:
    """添加仓库到清单 (owner/repo)。"""
    asyncio.run(_add(repo))


@config_group.command("remove")
@click.argument("repo")
def config_remove(repo: str) -> None:
    """从清单移除仓库 (owner/repo)。"""
    asyncio.run(_remove(repo))


@config_group.command("discover")
@click.option(
    "--token",
    default=None,
    envvar="GITHUB_TOKEN",
    help="GitHub Token（可通过 GITHUB_TOKEN 环境变量提供）",
)
def config_discover(token: str | None) -> None:
    """扫描你提过 PR 的所有仓库，自动加入清单。"""
    asyncio.run(_discover(token))


@config_group.command("set")
@click.argument("key")
@click.argument("value")
def config_set(key: str, value: str) -> None:
    """设置配置项。

    \b
    支持的 key:
      github.token        GitHub 访问令牌
      llm.base_url        LLM API 地址
      llm.api_key         LLM API Key
      llm.model           模型名称
      llm.max_tokens      最大输出 token 数
      llm.temperature     采样温度
      report.detail       默认报告详细程度 (simple/standard/detailed)
      report.output_dir   默认输出目录

    \b
    示例:
      gh-weekly config set llm.model gpt-4o
      gh-weekly config set report.detail standard
    """
    asyncio.run(_set(key, value))


@config_group.command("unset")
@click.argument("key")
def config_unset(key: str) -> None:
    """删除配置项（恢复默认值）。"""
    asyncio.run(_unset(key))


# ── 异步实现 ──────────────────────────────────────────────────


async def _show() -> None:
    from gh_weekly.config.model import AppConfig

    config = await ConfigManager.load()

    click.secho("GitHub 配置", fg="cyan", bold=True)
    click.echo(f"  token: {'***' if config.github.token else '(未设置)'}")

    click.secho("\nLLM 配置", fg="cyan", bold=True)
    click.echo(f"  base_url:    {config.llm.base_url}")
    click.echo(f"  api_key:     {'***' if config.llm.api_key else '(未设置)'}")
    click.echo(f"  model:       {config.llm.model}")
    click.echo(f"  max_tokens:  {config.llm.max_tokens}")
    click.echo(f"  temperature: {config.llm.temperature}")

    click.secho("\n报告偏好", fg="cyan", bold=True)
    click.echo(f"  detail:     {config.report.detail.value}")
    click.echo(f"  output_dir: {config.report.output_dir}")

    click.secho(f"\n仓库清单 ({len(config.repos)} 个)", fg="cyan", bold=True)
    for repo in config.repos:
        click.echo(f"  - {repo}")


async def _list() -> None:
    config = await ConfigManager.load()
    if not config.repos:
        click.echo("仓库清单为空。运行 gh-weekly config discover 或 gh-weekly config add 添加。")
        return
    for repo in config.repos:
        click.echo(repo)


async def _add(repo: str) -> None:
    _validate_repo_format(repo)
    await ConfigManager.repo_add(repo)
    click.echo(f"✓ 已添加 {repo}")


async def _remove(repo: str) -> None:
    config = await ConfigManager.load()
    if repo not in config.repos:
        click.echo(f"⚠ {repo} 不在仓库清单中", err=True)
        sys.exit(1)
    await ConfigManager.repo_remove(repo)
    click.echo(f"✓ 已移除 {repo}")


async def _discover(token: str | None) -> None:
    from gh_weekly.core.auth import resolve_token
    from gh_weekly.core.repo_list import discover_user_repos

    if not token:
        try:
            config = await ConfigManager.load()
            auth = await resolve_token(config)
            token = auth.token
        except Exception as e:
            click.secho(f"❌ 未找到 GitHub Token: {e}", fg="red")
            click.echo("请设置 GITHUB_TOKEN 环境变量或运行 gh-weekly config set github.token <token>")
            sys.exit(1)

    click.echo("正在扫描你提过 PR 的仓库...")
    try:
        async with httpx.AsyncClient() as client:
            repos = await discover_user_repos(client, token)
    except Exception as e:
        click.secho(f"❌ 仓库发现失败: {e}", fg="red")
        sys.exit(1)

    await ConfigManager.repo_set_all(repos)
    click.secho(f"✓ 发现 {len(repos)} 个仓库，已更新清单:", fg="green")
    for repo in repos:
        click.echo(f"  - {repo}")


async def _set(key: str, value: str) -> None:
    try:
        await ConfigManager.set(key, value)

        # 特殊处理 detail 值的校验
        if key == "report.detail" and value not in ("simple", "standard", "detailed"):
            click.secho(f"⚠ detail 应为 simple/standard/detailed，但你设置了 '{value}'", fg="yellow")

        click.echo(f"✓ 已设置 {key} = {value}")
    except Exception as e:
        click.secho(f"❌ 设置失败: {e}", fg="red")
        sys.exit(1)


async def _unset(key: str) -> None:
    try:
        await ConfigManager.unset(key)
        click.echo(f"✓ 已删除 {key}（恢复默认值）")
    except Exception as e:
        click.secho(f"❌ 删除失败: {e}", fg="red")
        sys.exit(1)


def _validate_repo_format(repo: str) -> None:
    """校验 owner/repo 格式。"""
    parts = repo.split("/")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        click.secho(f"❌ 仓库格式应为 owner/repo，得到: {repo}", fg="red")
        sys.exit(1)
