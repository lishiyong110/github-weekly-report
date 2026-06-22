"""LLM Prompt 模板。

将原始报告数据压缩为 LLM 友好的紧凑文本格式。
"""

from __future__ import annotations

from gh_weekly.core.github_client import ReportData, RepoActivity
from gh_weekly.core.time_window import TimeWindow

SYSTEM_PROMPT = """\
你是 GitHub 项目进展分析师。基于提供的本周数据，生成一份结构化的中文摘要。

要求：
1. 本周亮点（2-3 条最有价值的进展，用项目符号列出）
2. 需要你关注的事项（如你的 PR 需要修改、重要 issue 需要参与讨论）
3. 整体趋势（项目活跃度上升/下降/正常）

用简洁的中文回答，控制在 500 字以内。"""


def build_prompts(
    data: ReportData,
    window: TimeWindow,
) -> tuple[str, str]:
    """构建 system + user prompt。

    Returns:
        (system_prompt, user_prompt)
    """
    user = _build_user_prompt(data, window)
    return SYSTEM_PROMPT, user


def _build_user_prompt(data: ReportData, window: TimeWindow) -> str:
    parts: list[str] = []
    parts.append(f"时间范围: {window.display()}")
    parts.append("")

    # 我的 PR
    parts.append("=== 我的 PR ===")
    if data.user_prs:
        for pr in data.user_prs:
            review = (
                f" | 审查: {', '.join(pr.review_states)}"
                if pr.review_states
                else ""
            )
            parts.append(
                f"- [{pr.repo}] {pr.title} ({pr.state}) — "
                f"更新: {pr.updated_at[:10]} | "
                f"评论: {pr.comments_count}{review}"
            )
    else:
        parts.append("（本周无你的 PR）")
    parts.append("")

    # 仓库动态
    parts.append("=== 仓库动态 ===")
    if data.repos:
        for name, activity in data.repos.items():
            parts.append(f"## {name}")
            if activity.merged_prs:
                parts.append(f"  PR 合入 ({len(activity.merged_prs)}):")
                for pr in activity.merged_prs[:5]:
                    parts.append(f"    - {pr.title} (by {pr.author})")
                if len(activity.merged_prs) > 5:
                    parts.append(f"    ... 还有 {len(activity.merged_prs) - 5} 个")
            if activity.new_issues:
                parts.append(f"  新 Issue ({len(activity.new_issues)}):")
                for iss in activity.new_issues[:5]:
                    labels = f" [{', '.join(iss.labels)}]" if iss.labels else ""
                    parts.append(f"    - {iss.title} (by {iss.author}){labels}")
                if len(activity.new_issues) > 5:
                    parts.append(f"    ... 还有 {len(activity.new_issues) - 5} 个")
            if activity.releases:
                parts.append(f"  新 Release ({len(activity.releases)}):")
                for rel in activity.releases[:3]:
                    parts.append(f"    - {rel.tag} ({rel.published_at[:10]})")
            if activity.discussions:
                answered = sum(1 for d in activity.discussions if d.is_answered)
                parts.append(
                    f"  活跃 Discussion ({len(activity.discussions)}, "
                    f"已回答 {answered}):"
                )
                for d in activity.discussions[:3]:
                    status = " [已回答]" if d.is_answered else ""
                    parts.append(f"    - {d.title} ({d.category}){status}")
            parts.append("")
    else:
        parts.append("（本周无仓库动态）")

    return "\n".join(parts)
