"""仓库发现 —— 扫描用户提过 PR 的所有仓库。"""

from __future__ import annotations

import httpx

DISCOVER_QUERY = """
query($cursor: String) {
  viewer {
    pullRequests(
      first: 100
      after: $cursor
      orderBy: {field: CREATED_AT, direction: DESC}
    ) {
      pageInfo {
        hasNextPage
        endCursor
      }
      nodes {
        repository {
          nameWithOwner
        }
      }
    }
  }
}
"""


async def discover_user_repos(
    client: httpx.AsyncClient,
    token: str,
) -> list[str]:
    """分页查询用户所有 PR，提取唯一的仓库 full_name。

    Args:
        client: httpx 异步客户端。
        token: GitHub Personal Access Token。

    Returns:
        排序后的仓库清单 (owner/repo 格式)。
    """
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
    }

    seen: set[str] = set()
    cursor: str | None = None
    has_next = True

    while has_next:
        variables: dict[str, str | None] = {"cursor": cursor}
        resp = await client.post(
            "https://api.github.com/graphql",
            json={"query": DISCOVER_QUERY, "variables": variables},
            headers=headers,
            timeout=30.0,
        )
        resp.raise_for_status()
        body = resp.json()

        if "errors" in body:
            _raise_graphql_error(body["errors"])

        viewer = body.get("data", {}).get("viewer", {})
        prs = viewer.get("pullRequests", {})
        page_info = prs.get("pageInfo", {})
        nodes = prs.get("nodes", [])

        for node in nodes:
            repo = node.get("repository", {})
            name = repo.get("nameWithOwner")
            if name:
                seen.add(name)

        has_next = page_info.get("hasNextPage", False)
        cursor = page_info.get("endCursor")

    return sorted(seen)


def _raise_graphql_error(errors: list[dict]) -> None:
    """将 GraphQL 错误转为 Python 异常。"""
    from gh_weekly.exceptions import AuthError, RateLimitError

    for err in errors:
        err_type = err.get("type", "")
        message = err.get("message", "")

        if err_type in ("UNAUTHORIZED",) or "401" in message:
            raise AuthError("GitHub 认证失败")
        if err_type == "RATE_LIMITED" or "rate limit" in message.lower():
            raise RateLimitError()

    raise ValueError(f"GraphQL 查询失败: {errors}")
