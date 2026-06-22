"""test_markdown.py —— Markdown 渲染测试。"""

from gh_weekly.output.markdown import MarkdownRenderer, _date_short, _state_emoji


class TestFilters:
    def test_state_emoji(self):
        assert _state_emoji("MERGED") == "✅"
        assert _state_emoji("OPEN") == "🟡"
        assert _state_emoji("CLOSED") == "❌"
        assert _state_emoji("unknown") == "❓"
        assert _state_emoji("") == "❓"

    def test_date_short(self):
        assert _date_short("2026-06-20T10:00:00Z") == "2026-06-20"
        assert _date_short("") == ""
        assert _date_short("2026-06-20") == "2026-06-20"  # already short


class TestMarkdownRenderer:
    def test_render_with_data(self, sample_report_data):
        from gh_weekly.core.time_window import TimeWindow

        window = TimeWindow.parse("2026-06-15", "2026-06-22")

        renderer = MarkdownRenderer()
        output = renderer.render(
            window=window,
            detail="standard",
            user_prs=[],  # let it render from sample data (but we pass empty for simple test)
            repos={},
            ai_summary=None,
            ai_available=False,
            errors=[],
        )

        assert "GitHub 周报" in output
        assert "2026-06-15 ~ 2026-06-22" in output
        assert "我的 PR 进展" in output
        assert "仓库动态" in output

    def test_render_with_errors(self):
        from gh_weekly.core.time_window import TimeWindow
        from gh_weekly.core.github_client import ErrorEntry

        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        errors = [
            ErrorEntry(repo="bad/repo", message="仓库 bad/repo 无权限访问"),
            ErrorEntry(repo=None, message="AI 摘要生成失败: timeout"),
        ]

        renderer = MarkdownRenderer()
        output = renderer.render(
            window=window,
            detail="standard",
            user_prs=[],
            repos={},
            ai_summary=None,
            ai_available=False,
            errors=errors,
        )

        assert "异常清单" in output
        assert "bad/repo" in output
        assert "无权限访问" in output
        assert "AI 摘要生成失败" in output

    def test_render_with_ai_summary(self):
        from gh_weekly.core.time_window import TimeWindow

        window = TimeWindow.parse("2026-06-15", "2026-06-22")

        renderer = MarkdownRenderer()
        output = renderer.render(
            window=window,
            detail="detailed",
            user_prs=[],
            repos={},
            ai_summary="本周项目进展顺利。",
            ai_available=True,
            errors=[],
        )

        assert "AI 本周摘要" in output
        assert "本周项目进展顺利" in output
