"""test_auth.py —— 认证解析测试。"""

import pytest
from pathlib import Path

from gh_weekly.config.model import AppConfig
from gh_weekly.core.auth import resolve_token, AuthResult
from gh_weekly.exceptions import AuthError


class TestResolveToken:
    @pytest.mark.asyncio
    async def test_env_var_priority(self, monkeypatch):
        """环境变量优先级最高。"""
        monkeypatch.setenv("GITHUB_TOKEN", "env_token")
        config = AppConfig(github={"token": "config_token"})

        result = await resolve_token(config)

        assert result.token == "env_token"
        assert result.source == "env"

    @pytest.mark.asyncio
    async def test_config_fallback(self):
        """无环境变量时使用配置文件中的 token。"""
        config = AppConfig(github={"token": "config_token"})

        result = await resolve_token(config)

        assert result.token == "config_token"
        assert result.source == "config"

    @pytest.mark.asyncio
    async def test_no_token_raises(self, monkeypatch):
        """所有来源都无 token 时抛出 AuthError。"""
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)
        config = AppConfig()

        with pytest.raises(AuthError) as exc:
            await resolve_token(config)

        assert "GITHUB_TOKEN" in str(exc.value)

    @pytest.mark.asyncio
    async def test_gh_cli_fallback(self, tmp_path: Path, monkeypatch):
        """gh CLI hosts.yml 作为第二优先级。"""
        monkeypatch.delenv("GITHUB_TOKEN", raising=False)

        gh_config = tmp_path / "gh"
        gh_config.mkdir(parents=True)
        hosts_yml = gh_config / "hosts.yml"
        hosts_yml.write_text("github.com:\n  oauth_token: cli_token\n")

        # Patch Path.home() to return tmp_path for gh CLI lookup
        monkeypatch.setattr(
            "gh_weekly.core.auth.Path.home",
            classmethod(lambda cls: tmp_path),
        )

        config = AppConfig()
        result = await resolve_token(config)

        assert result.token == "cli_token"
        assert result.source == "gh_cli"
