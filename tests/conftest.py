"""pytest fixtures."""

from __future__ import annotations

from pathlib import Path
from unittest import mock

import pytest


@pytest.fixture
def temp_config_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """使用临时目录替代 ~/.config/gh-weekly。"""
    config_dir = tmp_path / "gh-weekly"
    config_dir.mkdir(parents=True)

    import gh_weekly.config.manager as mgr

    monkeypatch.setattr(mgr.ConfigManager, "CONFIG_DIR", config_dir)
    monkeypatch.setattr(mgr.ConfigManager, "CONFIG_FILE", config_dir / "config.yml")

    return config_dir


@pytest.fixture
def mock_github_token(monkeypatch: pytest.MonkeyPatch) -> str:
    """设置假的环境变量 GITHUB_TOKEN。"""
    token = "ghp_test123456789"
    monkeypatch.setenv("GITHUB_TOKEN", token)
    return token


@pytest.fixture
def sample_report_data():
    """返回一份样例 ReportData 用于测试。"""
    from gh_weekly.core.github_client import (
        Discussion,
        Issue,
        PullRequest,
        Release,
        RepoActivity,
        ReportData,
    )

    return ReportData(
        user_prs=[
            PullRequest(
                title="Fix login bug",
                number=42,
                state="MERGED",
                url="https://github.com/owner/repo/pull/42",
                repo="owner/repo",
                author="",
                comments_count=3,
                review_states=["APPROVED", "COMMENTED"],
                updated_at="2026-06-20T10:00:00Z",
            ),
            PullRequest(
                title="Add new feature",
                number=43,
                state="OPEN",
                url="https://github.com/owner/repo/pull/43",
                repo="owner/repo",
                author="",
                comments_count=1,
                review_states=["COMMENTED"],
                updated_at="2026-06-21T08:00:00Z",
            ),
        ],
        repos={
            "owner/repo": RepoActivity(
                repo_name="owner/repo",
                merged_prs=[
                    PullRequest(
                        title="Chore: update deps",
                        number=40,
                        state="MERGED",
                        url="https://github.com/owner/repo/pull/40",
                        repo="",
                        author="collaborator1",
                        comments_count=0,
                        review_states=[],
                        updated_at="2026-06-19T12:00:00Z",
                    ),
                ],
                new_issues=[
                    Issue(
                        title="Memory leak in worker",
                        number=101,
                        url="https://github.com/owner/repo/issues/101",
                        author="reporter1",
                        labels=["bug", "high-priority"],
                        created_at="2026-06-18T09:00:00Z",
                    ),
                ],
                releases=[
                    Release(
                        name="v1.2.0",
                        tag="v1.2.0",
                        url="https://github.com/owner/repo/releases/tag/v1.2.0",
                        published_at="2026-06-17T15:00:00Z",
                    ),
                ],
                discussions=[
                    Discussion(
                        title="Roadmap for Q3",
                        number=50,
                        url="https://github.com/owner/repo/discussions/50",
                        author="maintainer1",
                        category="General",
                        is_answered=True,
                        created_at="2026-06-16T14:00:00Z",
                    ),
                ],
            ),
        },
    )
