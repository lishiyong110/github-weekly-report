"""异常定义。"""


class GhWeeklyError(Exception):
    """所有 gh-weekly 异常的基类。"""

    exit_code: int = 1
    """进程退出码。"""

    def __init__(self, message: str, exit_code: int | None = None):
        super().__init__(message)
        if exit_code is not None:
            self.exit_code = exit_code

    @property
    def friendly_message(self) -> str:
        """用于报告中展示的用户友好信息。"""
        return str(self)


class ConfigError(GhWeeklyError):
    """配置缺失或无效。"""
    exit_code = 2


class AuthError(GhWeeklyError):
    """认证失败（所有模式下均为致命错误）。"""
    exit_code = 3


class GitHubAPIError(GhWeeklyError):
    """GitHub API 通用错误。"""
    exit_code = 4


class TokenExpiredError(AuthError):
    """GitHub Token 已过期。"""

    def __init__(self):
        super().__init__("GitHub Token 已过期，请重新生成。")

    @property
    def friendly_message(self) -> str:
        return "GitHub Token 已过期，请重新生成"


class RateLimitError(AuthError):
    """GitHub API 频率限制。"""

    def __init__(self, reset_at: str | None = None):
        msg = "GitHub API 频率限制"
        if reset_at:
            msg += f"，预计 {reset_at} 恢复"
        super().__init__(msg)

    @property
    def friendly_message(self) -> str:
        return "GitHub API 频率限制，请稍后重试"


class RepoAccessError(GitHubAPIError):
    """单个仓库无权限访问（仅影响该仓库）。"""

    def __init__(self, repo: str, reason: str = ""):
        self.repo = repo
        msg = f"仓库 {repo} 无权限访问"
        if reason:
            msg += f": {reason}"
        super().__init__(msg)

    @property
    def friendly_message(self) -> str:
        return f"仓库 {self.repo} 无权限访问"


class RepoDiscoveryError(GhWeeklyError):
    """仓库发现失败。"""
    exit_code = 5


class LLMError(GhWeeklyError):
    """AI 摘要生成失败。"""

    def __init__(self, message: str = "AI 摘要生成失败"):
        super().__init__(message)

    @property
    def friendly_message(self) -> str:
        return f"AI 摘要生成失败: {self}"


class NetworkError(GhWeeklyError):
    """网络错误（超时、连接失败）。"""

    def __init__(self, message: str = "网络请求失败"):
        super().__init__(message)

    @property
    def friendly_message(self) -> str:
        return f"网络请求失败: {self}"
