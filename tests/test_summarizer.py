"""test_summarizer.py —— AI 摘要模块测试。"""

import pytest
from gh_weekly.ai.prompt import build_prompts, SYSTEM_PROMPT
from gh_weekly.core.github_client import ReportData
from gh_weekly.core.time_window import TimeWindow


class TestPrompt:
    def test_build_prompts_returns_tuple(self, sample_report_data):
        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        system, user = build_prompts(sample_report_data, window)

        assert system == SYSTEM_PROMPT
        assert "2026-06-15 ~ 2026-06-22" in user
        assert "Fix login bug" in user
        assert "Add new feature" in user
        assert "owner/repo" in user
        assert "Memory leak" in user
        assert "v1.2.0" in user

    def test_empty_data(self):
        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        data = ReportData()
        _, user = build_prompts(data, window)

        assert "（本周无你的 PR）" in user
        assert "（本周无仓库动态）" in user

    def test_user_prompt_not_too_long(self, sample_report_data):
        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        _, user = build_prompts(sample_report_data, window)

        # Should be well under typical context limits
        assert len(user) < 4000


class TestAISummarizer:
    @pytest.mark.asyncio
    async def test_summarize_success(self, sample_report_data, httpx_mock):
        from gh_weekly.ai.summarizer import AISummarizer
        from gh_weekly.config.model import LLMConfig
        import httpx

        httpx_mock.add_response(
            url="https://api.test.com/v1/chat/completions",
            method="POST",
            json={
                "choices": [
                    {
                        "message": {
                            "content": "## 本周亮点\n- 项目进展顺利\n\n## 需要关注\n- 无特别需要关注的事项"
                        }
                    }
                ]
            },
        )

        config = LLMConfig(
            base_url="https://api.test.com",
            api_key="sk-test",
            model="test-model",
        )

        window = TimeWindow.parse("2026-06-15", "2026-06-22")

        async with httpx.AsyncClient() as client:
            summarizer = AISummarizer(client, config)
            result = await summarizer.summarize(sample_report_data, window)

        assert "本周亮点" in result
        assert "项目进展顺利" in result

    @pytest.mark.asyncio
    async def test_summarize_retry_on_429(self, sample_report_data, httpx_mock):
        from gh_weekly.ai.summarizer import AISummarizer
        from gh_weekly.config.model import LLMConfig
        import httpx

        # First call returns 429, second succeeds
        httpx_mock.add_response(
            url="https://api.test.com/v1/chat/completions",
            method="POST",
            status_code=429,
            headers={"Retry-After": "0"},
        )
        httpx_mock.add_response(
            url="https://api.test.com/v1/chat/completions",
            method="POST",
            json={
                "choices": [{"message": {"content": "Retry worked"}}]
            },
        )

        config = LLMConfig(
            base_url="https://api.test.com",
            api_key="sk-test",
            model="test-model",
        )
        window = TimeWindow.parse("2026-06-15", "2026-06-22")

        async with httpx.AsyncClient() as client:
            summarizer = AISummarizer(client, config)
            result = await summarizer.summarize(sample_report_data, window)

        assert result == "Retry worked"

    @pytest.mark.asyncio
    @pytest.mark.httpx_mock(assert_all_responses_were_requested=False)
    async def test_summarize_failure_raises_llm_error(self, sample_report_data, httpx_mock):
        from gh_weekly.ai.summarizer import AISummarizer
        from gh_weekly.config.model import LLMConfig
        from gh_weekly.exceptions import LLMError
        import httpx

        # Both calls fail
        httpx_mock.add_response(
            url="https://api.test.com/v1/chat/completions",
            method="POST",
            status_code=500,
        )
        httpx_mock.add_response(
            url="https://api.test.com/v1/chat/completions",
            method="POST",
            status_code=500,
        )

        config = LLMConfig(
            base_url="https://api.test.com",
            api_key="sk-test",
            model="test-model",
        )
        window = TimeWindow.parse("2026-06-15", "2026-06-22")

        async with httpx.AsyncClient() as client:
            summarizer = AISummarizer(client, config)
            with pytest.raises(LLMError):
                await summarizer.summarize(sample_report_data, window)
