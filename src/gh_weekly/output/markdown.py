"""Markdown 报告渲染。

使用 Jinja2 模板引擎，注册自定义过滤器。
支持 PackageLoader（wheel 安装）和 DictLoader（fallback）。
"""

from __future__ import annotations

import jinja2


# ── 模板字符串（作为 fallback） ────────────────────────────────

_TEMPLATE = r"""# GitHub 周报 {{ window.display() }}

## 🔵 我的 PR 进展

{% if user_prs %}
{% for pr in user_prs %}
- **[{{ pr.repo }}]** [{{ pr.title }}]({{ pr.url }})
  - 状态：{{ pr.state | state_emoji }} {{ pr.state_label }} | 💬 {{ pr.comments_count }} 评论{% if pr.review_states %} | 审查：{{ pr.review_states | join(', ') }}{% endif %}
  - 更新于 {{ pr.updated_at | date_short }}
{% endfor %}
{% else %}
本周没有你的 PR 更新。
{% endif %}

## 📊 仓库动态

{% if repos %}
{% for repo_name, activity in repos.items() %}
### {{ repo_name }}
{% if not activity.has_any %}
> 本周无新动态
{% else %}
{% if detail in ('standard', 'detailed') %}
{% if activity.merged_prs %}
#### 🔀 新合入的 PR（{{ activity.merged_prs | length }}）

{% for pr in activity.merged_prs %}
- [{{ pr.title }}]({{ pr.url }}) by _{{ pr.author }}_ （{{ pr.merged_at or pr.updated_at | date_short }}）
{% endfor %}

{% endif %}
{% if activity.new_issues %}
#### 🐛 新开的 Issue（{{ activity.new_issues | length }}）

{% for issue in activity.new_issues %}
- [{{ issue.title }}]({{ issue.url }}) by _{{ issue.author }}_{% if issue.labels %} — `{{ issue.labels | join('`, `') }}`{% endif %}
{% endfor %}

{% endif %}
{% if activity.releases %}
#### 🏷️ 新 Release（{{ activity.releases | length }}）

{% for release in activity.releases %}
- [{{ release.tag }}{% if release.name %} - {{ release.name }}{% endif %}]({{ release.url }}) （{{ release.published_at | date_short }}）
{% endfor %}

{% endif %}
{% if activity.discussions %}
#### 💬 活跃 Discussion（{{ activity.discussions | length }}）

{% for d in activity.discussions %}
- [{{ d.title }}]({{ d.url }}) by _{{ d.author }}_ （{{ d.category }}{% if d.is_answered %} ✅ 已回答{% endif %}）
{% endfor %}

{% endif %}
{% else %}
{% if activity.merged_prs %}🔀 {{ activity.merged_prs | length }} 个 PR 合入{% if activity.new_issues %} · {% endif %}{% endif %}{% if activity.new_issues %}🐛 {{ activity.new_issues | length }} 个新 Issue{% endif %}{% if activity.releases %} · 🏷️ {{ activity.releases | length }} 个 Release{% endif %}{% if activity.discussions %} · 💬 {{ activity.discussions | length }} 个 Discussion{% endif %}
{% endif %}
{% endif %}
{% endfor %}
{% else %}
本周无仓库动态。
{% endif %}

{% if detail == 'detailed' %}
## 🤖 AI 本周摘要

{% if ai_summary %}
{{ ai_summary }}
{% else %}
（未生成 AI 摘要{% if not ai_available %}：请先配置 LLM 并确保已安装依赖{% endif %}）
{% endif %}
{% endif %}

{% if errors %}
## ⚠️ 异常清单

{% for err in errors %}
- {% if err.repo %}`{{ err.repo }}`: {% endif %}{{ err.message }}
{% endfor %}
{% endif %}
"""


class MarkdownRenderer:
    """Jinja2 模板渲染器。"""

    TEMPLATE_NAME = "report.md.j2"

    def __init__(self) -> None:
        loader = self._create_loader()
        self._env = jinja2.Environment(
            loader=loader,
            autoescape=jinja2.select_autoescape(enabled_extensions=()),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._env.filters["date_short"] = _date_short
        self._env.filters["state_emoji"] = _state_emoji

    def _create_loader(self) -> jinja2.BaseLoader:
        """尝试 PackageLoader，失败则回落 DictLoader。"""
        try:
            return jinja2.PackageLoader("gh_weekly.output", "templates")
        except ValueError:
            return jinja2.DictLoader({self.TEMPLATE_NAME: _TEMPLATE})

    def render(self, **context) -> str:
        """渲染模板。"""
        template = self._env.get_template(self.TEMPLATE_NAME)
        return template.render(**context).strip() + "\n"


# ── 自定义过滤器 ──────────────────────────────────────────────


def _date_short(iso_str: str) -> str:
    """ISO 8601 → YYYY-MM-DD。"""
    if not iso_str:
        return ""
    return iso_str[:10]


def _state_emoji(state: str) -> str:
    """PR 状态 → emoji。"""
    state_upper = state.upper()
    if state_upper == "MERGED":
        return "✅"
    if state_upper == "OPEN":
        return "🟡"
    if state_upper == "CLOSED":
        return "❌"
    return "❓"
