"""test_config.py —— 配置模型和 ConfigManager 测试。"""

from __future__ import annotations

import pytest
from gh_weekly.config.manager import ConfigManager
from gh_weekly.config.model import AppConfig, DetailLevel, GitHubConfig


class TestAppConfig:
    def test_default_config(self):
        config = AppConfig()
        assert config.version == 1
        assert config.github.token is None
        assert config.llm.model == "gpt-4o"
        assert config.llm.max_tokens == 2048
        assert config.report.detail == DetailLevel.DETAILED
        assert config.repos == []

    def test_partial_override(self):
        config = AppConfig(github={"token": "ghp_test"}, repos=["a/b"])
        assert config.github.token == "ghp_test"
        assert config.repos == ["a/b"]
        assert config.llm.model == "gpt-4o"  # default unchanged


class TestConfigManager:
    @pytest.mark.asyncio
    async def test_load_default_when_no_file(self, temp_config_dir):
        config = await ConfigManager.load()
        assert config.version == 1
        assert config.repos == []

    @pytest.mark.asyncio
    async def test_save_and_load(self, temp_config_dir):
        config = AppConfig()
        config.repos = ["owner/repo"]
        config.llm.model = "gpt-4o-mini"

        await ConfigManager.save(config)
        loaded = await ConfigManager.load()

        assert loaded.repos == ["owner/repo"]
        assert loaded.llm.model == "gpt-4o-mini"

    @pytest.mark.asyncio
    async def test_set_and_get(self, temp_config_dir):
        await ConfigManager.set("llm.model", "claude-sonnet-4-6")
        value = await ConfigManager.get("llm.model")
        assert value == "claude-sonnet-4-6"

    @pytest.mark.asyncio
    async def test_set_int_with_comma(self, temp_config_dir):
        await ConfigManager.set("llm.max_tokens", "1,048,576")
        config = await ConfigManager.load()
        assert config.llm.max_tokens == 1048576

    @pytest.mark.asyncio
    async def test_set_int_with_underscore(self, temp_config_dir):
        await ConfigManager.set("llm.max_tokens", "1_048_576")
        config = await ConfigManager.load()
        assert config.llm.max_tokens == 1048576

    @pytest.mark.asyncio
    async def test_set_float(self, temp_config_dir):
        await ConfigManager.set("llm.temperature", "0.3")
        config = await ConfigManager.load()
        assert config.llm.temperature == 0.3

    @pytest.mark.asyncio
    async def test_set_bool(self, temp_config_dir):
        """Bool is coerced from string."""
        await ConfigManager.set("report.detail", "simple")
        config = await ConfigManager.load()
        assert config.report.detail == DetailLevel.SIMPLE

    @pytest.mark.asyncio
    async def test_unset_restores_default(self, temp_config_dir):
        await ConfigManager.set("llm.model", "claude-sonnet-4-6")
        await ConfigManager.unset("llm.model")
        config = await ConfigManager.load()
        assert config.llm.model == "gpt-4o"

    @pytest.mark.asyncio
    async def test_invalid_key_raises(self, temp_config_dir):
        with pytest.raises(Exception):
            await ConfigManager.set("llm.nonexistent", "value")

    @pytest.mark.asyncio
    async def test_repo_add_remove(self, temp_config_dir):
        await ConfigManager.repo_add("owner/repo")
        config = await ConfigManager.load()
        assert "owner/repo" in config.repos

        await ConfigManager.repo_remove("owner/repo")
        config = await ConfigManager.load()
        assert "owner/repo" not in config.repos

    @pytest.mark.asyncio
    async def test_repo_add_dedup(self, temp_config_dir):
        await ConfigManager.repo_add("a/b")
        await ConfigManager.repo_add("a/b")
        config = await ConfigManager.load()
        assert config.repos == ["a/b"]

    @pytest.mark.asyncio
    async def test_repo_set_all(self, temp_config_dir):
        await ConfigManager.repo_set_all(["c/d", "a/b", "e/f"])
        config = await ConfigManager.load()
        assert config.repos == ["a/b", "c/d", "e/f"]  # sorted
