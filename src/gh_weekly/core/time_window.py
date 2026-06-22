"""时间窗口计算。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass(frozen=True)
class TimeWindow:
    """报告覆盖的时间窗口。"""

    since: datetime
    until: datetime

    @classmethod
    def last_seven_days(cls) -> TimeWindow:
        """默认：最近 7 天。"""
        now = datetime.now(timezone.utc)
        return cls(since=now - timedelta(days=7), until=now)

    @classmethod
    def parse(cls, since_str: str | None, until_str: str | None) -> TimeWindow:
        """解析 YYYY-MM-DD 字符串，未提供则默认最近 7 天。"""
        if until_str:
            until = datetime.strptime(until_str, "%Y-%m-%d").replace(
                tzinfo=timezone.utc
            )
        else:
            until = datetime.now(timezone.utc)

        if since_str:
            since = datetime.strptime(since_str, "%Y-%m-%d").replace(
                tzinfo=timezone.utc
            )
        else:
            since = until - timedelta(days=7)

        if since >= until:
            raise ValueError(f"起始日期 {since_str} 必须早于结束日期 {until_str}")

        return cls(since=since, until=until)

    def to_graphql_vars(self) -> dict[str, str]:
        """转为 GraphQL 查询变量格式（ISO 8601）。"""
        return {
            "since": self.since.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "until": self.until.strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    def display(self) -> str:
        """人类可读的时间范围。"""
        return f"{self.since.strftime('%Y-%m-%d')} ~ {self.until.strftime('%Y-%m-%d')}"
