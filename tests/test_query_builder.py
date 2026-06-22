"""test_query_builder.py —— GraphQL 查询构建+拆分测试。"""

from gh_weekly.core.query_builder import BATCH_SIZE, build_batched_queries


class TestBuildBatchedQueries:
    def test_empty_repos(self):
        batches = build_batched_queries([])
        assert batches == []

    def test_single_batch(self):
        repos = [f"owner/repo{i}" for i in range(5)]
        batches = build_batched_queries(repos)
        assert len(batches) == 1
        query, mapping = batches[0]
        assert len(mapping) == 5
        # 第一批包含 viewer
        assert "viewer" in query
        # 别名正确
        for i in range(5):
            assert f"repo{i}:" in query
            assert mapping[i] == f"owner/repo{i}"

    def test_multi_batch(self):
        repos = [f"owner/repo{i}" for i in range(25)]
        batches = build_batched_queries(repos)
        assert len(batches) == 2

        # Batch 0: 20 repos + viewer
        q0, m0 = batches[0]
        assert len(m0) == 20
        assert "viewer" in q0

        # Batch 1: 5 repos, no viewer
        q1, m1 = batches[1]
        assert len(m1) == 5
        assert "viewer" not in q1

    def test_exactly_one_batch_size(self):
        repos = [f"owner/repo{i}" for i in range(BATCH_SIZE)]
        batches = build_batched_queries(repos)
        assert len(batches) == 1

    def test_all_batches_have_fragment(self):
        repos = [f"owner/repo{i}" for i in range(25)]
        batches = build_batched_queries(repos)
        for query, _ in batches:
            assert "fragment RepoActivity on Repository" in query
            assert "mergedPRs" in query
            assert "newIssues" in query
            assert "releases" in query
            assert "discussions" in query

    def test_query_has_correct_header(self):
        repos = ["a/b"]
        batches = build_batched_queries(repos)
        query, _ = batches[0]
        assert query.startswith("query($since: DateTime!) {")
