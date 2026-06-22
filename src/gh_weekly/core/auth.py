"""GitHub 认证解析。

三层优先级：
  1. 环境变量 GITHUB_TOKEN
  2. GitHub CLI 配置 (~/.config/gh/hosts.yml)
  3. 自定义配置 (config.yml 中的 github.token)
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

from gh_weekly.config.model import AppConfig
from gh_weekly.exceptions import AuthError


@dataclass(frozen=True)
class AuthResult:
    """认证结果。"""

    token: str
    """GitHub Token（绝不记录或打印）。"""

    source: str
    """Token 来源: "env" / "gh_cli" / "config"."""


async def resolve_token(config: AppConfig) -> AuthResult:
    """按优先级解析 GitHub Token。

    Raises:
        AuthError: 未找到任何可用 Token。
    """
    # Tier 1: 环境变量
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        return AuthResult(token=token, source="env")

    # Tier 2: gh CLI 配置
    gh_hosts = Path.home() / ".config" / "gh" / "hosts.yml"
    if gh_hosts.exists():
        try:
            hosts_data = yaml.safe_load(gh_hosts.read_text()) or {}
            token = (
                hosts_data.get("github.com", {})
                .get("oauth_token")
            )
            if token:
                return AuthResult(token=token, source="gh_cli")
        except (yaml.YAMLError, OSError):
            pass  # 解析失败，继续降级

    # Tier 3: 自定义配置
    if config.github.token:
        return AuthResult(token=config.github.token, source="config")

    raise AuthError(
        "未找到 GitHub Token。请通过以下任一方式提供：\n"
        "  1. 设置环境变量 GITHUB_TOKEN\n"
        "  2. 登录 gh CLI (gh auth login)\n"
        "  3. 运行 gh-weekly config set github.token <token>"
    )
