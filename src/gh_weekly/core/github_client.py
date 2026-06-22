"""GitHub GraphQL 异步客户端。

执行批量查询，解析响应为结构化数据模型。
"""

from __future__ import annotations

from dataclasses import dataclass, field

import httpx

from gh_weekly.core.query_builder import build_batched_queries
from gh_weekly.exceptions import (
    AuthError,
    GitHubAPIError,
    NetworkError,
    RateLimitError,
    RepoAccessError,
    TokenExpiredError,
)


# ── 数据模型 ──────────────────────────────────────────────────


@dataclass
class PullRequest:
    title: str
    number: int
    state: str  # "OPEN" | "MERGED" | "CLOSED"
    url: str
    repo: str  # "owner/repo"
    author: str
    comments_count: int
    review_states: list[str]
    updated_at: str


@dataclass
class Issue:
    title: str
    number: int
    url: str
    author: str
    labels: list[str]
    created_at: str


@dataclass
class Release:
    name: str | None
    tag: str
    url: str
    published_at: str


@dataclass
class Discussion:
    title: str
    number: int
    url: str
    author: str
    category: str
    is_answered: bool
    created_at: str


@dataclass
class RepoActivity:
    """单个仓库的一周动态。"""

    repo_name: str
    merged_prs: list[PullRequest] = field(default_factory=list)
    new_issues: list[Issue] = field(default_factory=list)
    releases: list[Release] = field(default_factory=list)
    discussions: list[Discussion] = field(default_factory=list)


@dataclass
class ErrorEntry:
    """容错模式下记录的异常信息。"""

    repo: str | None
    message: str


@dataclass
class ReportData:
    """报告所需的全部数据。"""

    user_prs: list[PullRequest] = field(default_factory=list)
    repos: dict[str, RepoActivity] = field(default_factory=dict)
    errors: list[ErrorEntry] = field(default_factory=list)


# ── 客户端 ────────────────────────────────────────────────────


class GitHubClient:
    """异步 GitHub GraphQL 客户端。

    不创建自己的 httpx.AsyncClient——由调用方传入以实现连接复用。
    """

    GRAPHQL_URL = "https://api.github.com/graphql"

    def __init__(self, client: httpx.AsyncClient, token: str):
        self._client = client
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
        }

    async def execute(self, query: str, variables: dict) -> dict:
        """单次 GraphQL 查询，返回 data dict。

        网络超时/连接失败：自动重试 1 次。

        Raises:
            AuthError / TokenExpiredError / RateLimitError: 认证级错误。
            RepoAccessError: 单仓库不可访问（调用方应 catch 后跳过）。
            GitHubAPIError: 其他 GraphQL 错误。
            NetworkError: 网络超时或连接失败（已重试）。
        """
        for attempt in range(2):
            try:
                resp = await self._client.post(
                    self.GRAPHQL_URL,
                    json={"query": query, "variables": variables},
                    headers=self._headers,
                    timeout=30.0,
                )
                break  # 请求成功，跳出重试循环
            except httpx.TimeoutException:
                if attempt == 0:
                    continue
                raise NetworkError("GitHub API 请求超时（已重试）")
            except httpx.ConnectError:
                if attempt == 0:
                    continue
                raise NetworkError("无法连接 GitHub API（已重试）")

        if resp.status_code == 401:
            raise TokenExpiredError()
        if resp.status_code == 403 and "rate limit" in resp.text.lower():
            raise RateLimitError()

        body = resp.json()

        if "errors" in body:
            self._classify_and_raise(body["errors"])

        return body.get("data", {})

    async def fetch_report_data(
        self,
        repos: list[str],
        since: str,
        until: str,
        strict: bool = False,
    ) -> ReportData:
        """批量查询并聚合结果。

        这是高层入口，由 report.py 调用。

        Args:
            repos: owner/repo 格式的仓库列表。
            since: GraphQL DateTime 变量（ISO 8601）。
            until: GraphQL DateTime 变量（ISO 8601）。
            strict: True 时遇到任何错误立即抛出。

        Returns:
            聚合后的 ReportData（容错模式下 errors 列表可能非空）。
        """
        result = ReportData()

        if not repos:
            return result

        batches = build_batched_queries(repos)
        variables = {"since": since}

        for query, mapping in batches:
            try:
                data = await self.execute(query, variables)
            except (RepoAccessError, NetworkError) as e:
                if strict:
                    raise
                # 整批失败 → 为批次内每个仓库记录错误
                for repo_name in mapping:
                    result.errors.append(
                        ErrorEntry(repo=repo_name, message=e.friendly_message)
                    )
                continue
            except (AuthError, TokenExpiredError, RateLimitError):
                raise  # 认证/限流错误始终致命
            except GitHubAPIError as e:
                if strict:
                    raise
                for repo_name in mapping:
                    result.errors.append(
                        ErrorEntry(repo=repo_name, message=e.friendly_message)
                    )
                continue

            # 解析 viewer PRs（仅在第一批）
            viewer = data.get("viewer")
            if viewer is not None:
                result.user_prs = _parse_user_prs(viewer)

            # 解析每个仓库的活动
            for idx, repo_name in enumerate(mapping):
                alias = f"repo{idx}"
                raw = data.get(alias)
                if raw is not None:
                    result.repos[repo_name] = _parse_repo_activity(repo_name, raw)
                else:
                    result.errors.append(
                        ErrorEntry(repo=repo_name, message=f"仓库 {repo_name} 返回空数据")
                    )

        return result

    def _classify_and_raise(self, errors: list[dict]) -> None:
        """将 GraphQL errors 分类并抛出对应异常。"""
        for err in errors:
            err_type = err.get("type", "")
            message = err.get("message", "")

            if err_type == "NOT_FOUND" or "not found" in message.lower():
                # 尝试从 path 中提取仓库名
                path = err.get("path", [])
                repo = path[0] if path else "unknown"
                raise RepoAccessError(repo=repo, reason=message)

            if err_type in ("UNAUTHORIZED",) or "401" in message:
                raise TokenExpiredError()

            if err_type == "RATE_LIMITED" or "rate limit" in message.lower():
                raise RateLimitError()

        raise GitHubAPIError(
            "; ".join(e.get("message", str(e)) for e in errors)
        )


# ── 响应解析 ──────────────────────────────────────────────────


def _parse_user_prs(viewer: dict) -> list[PullRequest]:
    nodes = viewer.get("pullRequests", {}).get("nodes", [])
    prs: list[PullRequest] = []

    for node in nodes:
        if node is None:
            continue
        repo = node.get("repository", {})
        reviews = [
            r.get("state", "UNKNOWN")
            for r in (node.get("reviews", {}) or {}).get("nodes", []) or []
            if r is not None
        ]
        prs.append(
            PullRequest(
                title=node.get("title", ""),
                number=node.get("number", 0),
                state=node.get("state", "UNKNOWN"),
                url=node.get("url", ""),
                repo=repo.get("nameWithOwner", ""),
                author="",  # viewer PRs 的作者就是当前用户，GraphQL 不显式返回
                comments_count=(node.get("comments", {}) or {}).get("totalCount", 0),
                review_states=reviews,
                updated_at=node.get("updatedAt", ""),
            )
        )
    return prs


def _parse_repo_activity(repo_name: str, raw: dict) -> RepoActivity:
    """解析单个仓库的 RepoActivity 片段。"""
    return RepoActivity(
        repo_name=repo_name,
        merged_prs=_parse_pr_list(raw.get("mergedPRs", {}) or {}),
        new_issues=_parse_issue_list(raw.get("newIssues", {}) or {}),
        releases=_parse_release_list(raw.get("releases", {}) or {}),
        discussions=_parse_discussion_list(raw.get("discussions", {}) or {}),
    )


def _parse_pr_list(parent: dict) -> list[PullRequest]:
    prs: list[PullRequest] = []
    for node in (parent.get("nodes", []) or []):
        if node is None:
            continue
        prs.append(
            PullRequest(
                title=node.get("title", ""),
                number=node.get("number", 0),
                state="MERGED",
                url=node.get("url", ""),
                repo="",
                author=(node.get("author") or {}).get("login", ""),
                comments_count=0,
                review_states=[],
                updated_at=node.get("createdAt", ""),
            )
        )
    return prs


def _parse_issue_list(parent: dict) -> list[Issue]:
    issues: list[Issue] = []
    for node in (parent.get("nodes", []) or []):
        if node is None:
            continue
        labels = [
            l.get("name", "")
            for l in (node.get("labels", {}) or {}).get("nodes", []) or []
            if l is not None
        ]
        issues.append(
            Issue(
                title=node.get("title", ""),
                number=node.get("number", 0),
                url=node.get("url", ""),
                author=(node.get("author") or {}).get("login", ""),
                labels=labels,
                created_at=node.get("createdAt", ""),
            )
        )
    return issues


def _parse_release_list(parent: dict) -> list[Release]:
    releases: list[Release] = []
    for node in (parent.get("nodes", []) or []):
        if node is None:
            continue
        releases.append(
            Release(
                name=node.get("name"),
                tag=node.get("tagName", ""),
                url=node.get("url", ""),
                published_at=node.get("publishedAt", ""),
            )
        )
    return releases


def _parse_discussion_list(parent: dict) -> list[Discussion]:
    discussions: list[Discussion] = []
    for node in (parent.get("nodes", []) or []):
        if node is None:
            continue
        discussions.append(
            Discussion(
                title=node.get("title", ""),
                number=node.get("number", 0),
                url=node.get("url", ""),
                author=(node.get("author") or {}).get("login", ""),
                category=(node.get("category") or {}).get("name", ""),
                is_answered=node.get("answerChosenAt") is not None,
                created_at=node.get("createdAt", ""),
            )
        )
    return discussions
