"""输出管理 —— stdout 打印 + 文件落盘。"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import click


class OutputWriter:
    """将报告同时输出到终端和文件。"""

    def __init__(
        self,
        output_dir: Path,
        filename: str | None = None,
    ) -> None:
        self._output_dir = output_dir
        if filename:
            self._filename = Path(filename).name
        else:
            self._filename = f"gh-weekly-{datetime.now():%Y-%m-%d}.md"

    async def write(self, content: str) -> Path:
        """打印到 stdout 并写入文件。

        Returns:
            写入的文件路径。
        """
        # stdout
        print(content)

        # 文件
        self._output_dir.mkdir(parents=True, exist_ok=True)
        filepath = self._output_dir / self._filename
        import asyncio

        await asyncio.to_thread(
            filepath.write_text, content, encoding="utf-8"
        )

        click.echo(f"\n📄 报告已保存至: {filepath}", err=True)
        return filepath
