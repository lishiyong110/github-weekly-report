"""pydantic 配置模型。"""

from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, Field


class DetailLevel(StrEnum):
    """报告详细程度。"""

    SIMPLE = "simple"
    STANDARD = "standard"
    DETAILED = "detailed"


class GitHubConfig(BaseModel):
    """GitHub 认证配置。"""

    token: str | None = Field(default=None, description="GitHub Personal Access Token")


class LLMConfig(BaseModel):
    """LLM 配置（OpenAI 兼容接口）。"""

    base_url: str = Field(
        default="https://api.openai.com/v1",
        description="OpenAI 兼容 API 地址",
    )
    api_key: str | None = Field(default=None, description="API Key")
    model: str = Field(default="gpt-4o", description="模型名称")
    max_tokens: int = Field(default=2048, ge=1, le=1_048_576, description="最大输出 token")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="采样温度")


class ReportPreferences(BaseModel):
    """报告偏好设置。"""

    detail: DetailLevel = Field(
        default=DetailLevel.DETAILED,
        description="默认报告详细程度",
    )
    output_dir: Path = Field(
        default=Path("."),
        description="默认输出目录",
    )


class AppConfig(BaseModel):
    """应用总配置。"""

    version: int = Field(default=1, description="配置文件版本号")
    github: GitHubConfig = Field(default_factory=GitHubConfig)
    llm: LLMConfig = Field(default_factory=LLMConfig)
    repos: list[str] = Field(default_factory=list, description="我贡献过的仓库列表")
    report: ReportPreferences = Field(default_factory=ReportPreferences)
