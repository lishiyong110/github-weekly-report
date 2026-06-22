"""GraphQL 查询构建。

单次查询组装所有仓库动态（通过 GraphQL 别名）。超过 20 个仓库时自动
拆分为多批次查询。viewer { pullRequests } 只在第一批次中出现，避免重复。
"""

from __future__ import annotations

BATCH_SIZE = 20
"""每批次最多的仓库别名数。"""


# ── GraphQL 片段 ─────────────────────────────────────────────


FRAGMENT_REPO_ACTIVITY = """
fragment RepoActivity on Repository {
  mergedPRs: pullRequests(
    first: 20
    states: MERGED
    orderBy: {field: CREATED_AT, direction: DESC}
  ) {
    nodes {
      title
      number
      url
      createdAt
      mergedAt
      author { login }
    }
  }
  newIssues: issues(
    first: 20
    states: OPEN
    orderBy: {field: CREATED_AT, direction: DESC}
    filterBy: {since: $since}
  ) {
    nodes {
      title
      number
      url
      createdAt
      author { login }
      labels(first: 5) { nodes { name } }
    }
  }
  releases(
    first: 10
    orderBy: {field: CREATED_AT, direction: DESC}
  ) {
    nodes {
      name
      tagName
      url
      publishedAt
    }
  }
  discussions(
    first: 10
    orderBy: {field: CREATED_AT, direction: DESC}
  ) {
    nodes {
      title
      number
      url
      createdAt
      author { login }
      category { name }
      answerChosenAt
    }
  }
}
"""

VIEWER_PRS = """
  viewer {
    pullRequests(
      first: 50
      orderBy: {field: UPDATED_AT, direction: DESC}
    ) {
      nodes {
        title
        number
        state
        url
        updatedAt
        repository { nameWithOwner }
        reviews(last: 5) {
          nodes { state author { login } }
        }
        comments { totalCount }
      }
    }
  }
"""


def build_batched_queries(
    repos: list[str],
) -> list[tuple[str, list[str]]]:
    """将仓库列表拆分为多批次查询。

    Args:
        repos: owner/repo 格式的仓库列表。

    Returns:
        [(query_string, alias_mapping), ...]——
        alias_mapping[i] 是 batch 中第 i 个仓库的 owner/repo。
    """
    batches: list[tuple[str, list[str]]] = []

    for i in range(0, len(repos), BATCH_SIZE):
        batch = repos[i : i + BATCH_SIZE]
        include_viewer = i == 0
        query, mapping = _build_single_query(batch, include_viewer)
        batches.append((query, mapping))

    return batches


def _build_single_query(
    repos: list[str],
    include_viewer: bool = True,
) -> tuple[str, list[str]]:
    """构建单次查询。

    Returns:
        (query_string, alias_mapping)——
        alias_mapping[i] 对应别名 repo{i} 的仓库 full_name。
    """
    if len(repos) > BATCH_SIZE:
        raise ValueError(f"单次查询最多 {BATCH_SIZE} 个仓库，收到 {len(repos)}")

    parts: list[str] = []

    # viewer 块（仅第一批）
    if include_viewer:
        parts.append(VIEWER_PRS)

    # 仓库别名块
    mapping: list[str] = []
    for idx, repo in enumerate(repos):
        owner, name = repo.split("/", 1)
        block = f"""
  repo{idx}: repository(owner: "{owner}", name: "{name}") {{
    ...RepoActivity
  }}"""
        parts.append(block)
        mapping.append(repo)

    query = (
        "query($since: DateTime!) {"
        + "".join(parts)
        + "\n}\n"
        + FRAGMENT_REPO_ACTIVITY
    )
    return query, mapping
