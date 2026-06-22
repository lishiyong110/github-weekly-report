"""test_time_window.py —— 时间窗口计算测试。"""

from datetime import datetime, timedelta, timezone

from gh_weekly.core.time_window import TimeWindow


class TestTimeWindow:
    def test_default_window_is_7_days(self):
        window = TimeWindow.last_seven_days()
        delta = window.until - window.since
        assert delta == timedelta(days=7)
        assert window.until.tzinfo == timezone.utc

    def test_parse_with_dates(self):
        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        assert window.since == datetime(2026, 6, 15, tzinfo=timezone.utc)
        assert window.until == datetime(2026, 6, 22, tzinfo=timezone.utc)

    def test_parse_since_only(self):
        """仅有 since 时，until 默认 now，窗口为 since→now（可能非 7 天）。"""
        window = TimeWindow.parse("2026-06-15", None)
        assert window.since == datetime(2026, 6, 15, tzinfo=timezone.utc)
        assert window.until > window.since

    def test_parse_invalid_range_raises(self):
        import pytest

        with pytest.raises(ValueError):
            TimeWindow.parse("2026-06-22", "2026-06-15")

    def test_to_graphql_vars(self):
        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        vars = window.to_graphql_vars()
        assert vars["since"] == "2026-06-15T00:00:00Z"
        assert vars["until"] == "2026-06-22T00:00:00Z"

    def test_display(self):
        window = TimeWindow.parse("2026-06-15", "2026-06-22")
        assert window.display() == "2026-06-15 ~ 2026-06-22"
