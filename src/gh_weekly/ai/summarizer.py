"""AI 摘要模块 —— OpenAI 兼容 Chat Completions API。

包含自动重试（429 / 超时），一次重试。
"""

from __future__ import annotations

import httpx

from gh_weekly.ai.prompt import build_prompts
from gh_weekly.config.model import LLMConfig
from gh_weekly.core.github_client import ReportData
from gh_weekly.core.time_window import TimeWindow
from gh_weekly.exceptions import LLMError, NetworkError


class AISummarizer:
    """OpenAI 兼容 Chat Completions 调用封装。

    不创建自己的 httpx.AsyncClient——由调用方传入以复用连接。
    """

    def __init__(self, client: httpx.AsyncClient, config: LLMConfig) -> None:
        self._client = client
        self._config = config

    async def summarize(self, data: ReportData, window: TimeWindow) -> str:
        """生成 AI 摘要。

        Returns:
            摘要文本。

        Raises:
            LLMError: 调用失败（含重试后）。
        """
        system_prompt, user_prompt = build_prompts(data, window)

        for attempt in range(2):  # 首次 + 1 次重试
            try:
                resp = await self._client.post(
                    f"{self._config.base_url.rstrip('/')}/v1/chat/completions",
                    json={
                        "model": self._config.model,
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_prompt},
                        ],
                        "max_tokens": self._config.max_tokens,
                        "temperature": self._config.temperature,
                    },
                    headers={
                        "Authorization": f"Bearer {self._config.api_key}",
                        "Content-Type": "application/json",
                    },
                    timeout=60.0,
                    follow_redirects=True,
                )

                if resp.status_code == 429:
                    if attempt == 0:
                        # 等待 Retry-After 后重试
                        retry_after = resp.headers.get("Retry-After", "5")
                        import asyncio

                        await asyncio.sleep(float(retry_after))
                        continue
                    raise LLMError("LLM API 频率限制，重试后仍失败")

                if not resp.is_success:
                    raise LLMError(
                        f"LLM API 返回 {resp.status_code}: {resp.text[:200]}"
                    )

                body = resp.json()
                choices = body.get("choices", [])
                if not choices:
                    raise LLMError("LLM API 返回空 choices")

                return choices[0]["message"]["content"]

            except httpx.TimeoutException:
                if attempt == 0:
                    continue
                raise NetworkError("LLM API 请求超时，重试后仍失败")

            except httpx.ConnectError as e:
                if attempt == 0:
                    continue
                raise NetworkError(f"无法连接 LLM API: {e}")

        raise LLMError("LLM API 调用失败（已重试）")
