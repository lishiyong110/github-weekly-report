"""报告生成主编排器。

协调整个流程：
  配置加载 → 认证 → 时间窗口 → 数据获取 → 渲染 → 输出
"""

from __future__ import annotations

import httpx

from gh_weekly.config.manager import ConfigManager
from gh_weekly.config.model import DetailLevel
from gh_weekly.core.auth import resolve_token
from gh_weekly.core.github_client import ErrorEntry, GitHubClient, ReportData
from gh_weekly.core.time_window import TimeWindow
from gh_weekly.exceptions import AuthError, ConfigError, GhWeeklyError
from gh_weekly.output.markdown import MarkdownRenderer
from gh_weekly.output.writer import OutputWriter


async def generate_report(
    since: str | None = None,
    until: str | None = None,
    detail: str | None = None,
    output_path: str | None = None,
    no_ai: bool = False,
    strict: bool = False,
) -> int:
    """生成周报的主入口。

    Returns:
        进程退出码（0 = 成功）。
    """
    try:
        return await _generate_impl(
            since=since,
            until=until,
            detail=detail,
            output_path=output_path,
            no_ai=no_ai,
            strict=strict,
        )
    except AuthError as e:
        _echo_error(f"认证失败: {e}")
        return e.exit_code
    except ConfigError as e:
        _echo_error(f"配置错误: {e}")
        return e.exit_code
    except GhWeeklyError as e:
        _echo_error(str(e))
        return e.exit_code


async def _generate_impl(
    since: str | None,
    until: str | None,
    detail: str | None,
    output_path: str | None,
    no_ai: bool,
    strict: bool,
) -> int:
    # 1. 加载配置
    config = await ConfigManager.load()

    # 2. CLI 参数覆盖
    if detail:
        config.report.detail = DetailLevel(detail)

    # 3. 认证
    auth = await resolve_token(config)

    # 4. 时间窗口
    window = TimeWindow.parse(since, until)

    # 5. 校验仓库清单
    if not config.repos:
        raise ConfigError(
            "仓库清单为空。\n"
            "  运行 gh-weekly config discover 扫描你提过 PR 的仓库\n"
            "  或运行 gh-weekly config add owner/repo 手动添加"
        )

    errors: list[ErrorEntry] = []
    ai_summary: str | None = None
    report_data = ReportData()

    # 6. 数据获取
    async with httpx.AsyncClient(follow_redirects=True) as http_client:
        github = GitHubClient(http_client, auth.token)
        gql_vars = window.to_graphql_vars()

        try:
            report_data = await github.fetch_report_data(
                config.repos,
                gql_vars["since"],
                gql_vars.get("until", gql_vars["since"]),
                strict=strict,
            )
        except AuthError:
            raise
        except GhWeeklyError as e:
            if strict:
                raise
            errors.append(ErrorEntry(repo=None, message=e.friendly_message))

        # 7. AI 摘要（如果启用）
        should_ai = (
            not no_ai
            and config.report.detail == DetailLevel.DETAILED
            and config.llm.api_key is not None
        )
        ai_available = config.llm.api_key is not None

        if should_ai:
            try:
                from gh_weekly.ai.summarizer import AISummarizer

                summarizer = AISummarizer(http_client, config.llm)
                ai_summary = await summarizer.summarize(report_data, window)
            except GhWeeklyError as e:
                if strict:
                    raise
                errors.append(
                    ErrorEntry(repo=None, message=f"AI 摘要失败: {e.friendly_message}")
                )
            except Exception as e:
                if strict:
                    raise
                errors.append(ErrorEntry(repo=None, message=f"AI 摘要失败: {e}"))

        errors.extend(report_data.errors)

        # 8. 渲染
        renderer = MarkdownRenderer()
        markdown = renderer.render(
            window=window,
            detail=config.report.detail.value,
            user_prs=_prep_user_prs(report_data.user_prs),
            repos=_prep_repos(report_data.repos),
            ai_summary=ai_summary,
            ai_available=ai_available,
            errors=errors,
        )

        # 9. 输出
        writer = OutputWriter(
            output_dir=config.report.output_dir,
            filename=output_path,
        )
        await writer.write(markdown)

    return 0


# ── 模板数据准备 ──────────────────────────────────────────────


def _prep_user_prs(prs):
    """为模板准备用户 PR 数据（添加 state_label 等派生字段）。"""
    labels = {"MERGED": "已合入", "OPEN": "开放中", "CLOSED": "已关闭"}
    result = []
    for pr in prs:
        d = _to_dict(pr)
        d["state_label"] = labels.get(pr.state.upper(), pr.state)
        result.append(d)
    return result


def _prep_repos(repos: dict):
    """为模板准备仓库活动数据（添加 has_any 等派生字段）。"""
    result = {}
    for name, activity in repos.items():
        d = _to_dict(activity)
        d["has_any"] = bool(
            activity.merged_prs
            or activity.new_issues
            or activity.releases
            or activity.discussions
        )
        result[name] = d
    return result


def _to_dict(obj):
    """dataclass → dict（递归）。"""
    from dataclasses import fields, is_dataclass

    if is_dataclass(obj):
        return {f.name: _to_dict(getattr(obj, f.name)) for f in fields(obj)}
    if isinstance(obj, list):
        return [_to_dict(i) for i in obj]
    if isinstance(obj, dict):
        return {k: _to_dict(v) for k, v in obj.items()}
    return obj


def _echo_error(msg: str) -> None:
    import click

    click.secho(f"❌ {msg}", fg="red", err=True)
