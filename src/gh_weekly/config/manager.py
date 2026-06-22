"""配置读写管理。

使用 asyncio.to_thread 包裹 YAML I/O，保持接口一致 async。
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from gh_weekly.config.model import AppConfig
from gh_weekly.exceptions import ConfigError


class ConfigManager:
    """配置文件的加载、保存、读写。"""

    CONFIG_DIR: Path = Path.home() / ".config" / "gh-weekly"
    CONFIG_FILE: Path = CONFIG_DIR / "config.yml"

    # ── 公开方法 ──────────────────────────────────────────────

    @classmethod
    async def load(cls) -> AppConfig:
        """加载并校验配置文件。不存在时返回默认配置。"""
        if not cls.CONFIG_FILE.exists():
            return AppConfig()
        content = await _read_file(cls.CONFIG_FILE)
        try:
            data = yaml.safe_load(content) or {}
        except yaml.YAMLError as e:
            raise ConfigError(f"配置文件格式错误: {e}") from e
        try:
            return AppConfig(**data)
        except Exception as e:
            raise ConfigError(f"配置校验失败: {e}") from e

    @classmethod
    async def save(cls, config: AppConfig) -> None:
        """原子写入配置文件。"""
        cls.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        yaml_str = yaml.safe_dump(
            config.model_dump(exclude_none=True, mode="json"),
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )
        tmp = cls.CONFIG_FILE.with_suffix(".tmp")
        await _write_file(tmp, yaml_str)
        os.replace(tmp, cls.CONFIG_FILE)

    @classmethod
    async def get(cls, key_path: str) -> Any:
        """按点分隔路径读取配置值。

        Example: "llm.base_url", "report.detail"
        """
        config = await cls.load()
        return _get_by_path(config, key_path)

    @classmethod
    async def set(cls, key_path: str, value: str) -> None:
        """按点分隔路径设置配置值，自动类型转换。

        Example: config set llm.temperature 0.3
        """
        config = await cls.load()
        _set_by_path(config, key_path, value)

        # 通过重新构造 AppConfig 来触发 pydantic 校验
        validated = AppConfig(**config.model_dump())
        await cls.save(validated)

    @classmethod
    async def unset(cls, key_path: str) -> None:
        """删除指定配置项（重置为默认值）。"""
        config = await cls.load()
        _unset_by_path(config, key_path)
        await cls.save(config)

    @classmethod
    async def repo_add(cls, repo: str) -> None:
        """添加仓库到清单（去重）。"""
        config = await cls.load()
        if repo not in config.repos:
            config.repos.append(repo)
            config.repos.sort()
            await cls.save(config)

    @classmethod
    async def repo_remove(cls, repo: str) -> None:
        """从清单移除仓库。"""
        config = await cls.load()
        if repo in config.repos:
            config.repos.remove(repo)
            await cls.save(config)

    @classmethod
    async def repo_set_all(cls, repos: list[str]) -> None:
        """批量替换仓库清单（用于 discover）。"""
        config = await cls.load()
        config.repos = sorted(set(repos))
        await cls.save(config)


# ── 内部辅助 ──────────────────────────────────────────────────


async def _read_file(path: Path) -> str:
    return await _to_thread(path.read_text, encoding="utf-8")


async def _write_file(path: Path, content: str) -> None:
    await _to_thread(path.write_text, content, encoding="utf-8")


async def _to_thread(func, *args, **kwargs):
    import asyncio

    return await asyncio.to_thread(func, *args, **kwargs)


def _get_by_path(config: AppConfig, key_path: str) -> Any:
    parts = key_path.split(".")
    current: Any = config
    for part in parts:
        if hasattr(current, part):
            current = getattr(current, part)
        else:
            raise ConfigError(f"配置项 '{key_path}' 不存在")
    return current


def _set_by_path(config: AppConfig, key_path: str, value: str) -> None:
    """按路径设置值，自动根据字段类型转换 value。"""
    parts = key_path.split(".")
    current: Any = config
    for part in parts[:-1]:
        if hasattr(current, part):
            current = getattr(current, part)
        else:
            raise ConfigError(f"配置项 '{key_path}' 不存在")
    last = parts[-1]

    if not hasattr(current, last):
        raise ConfigError(f"配置项 '{key_path}' 不存在")

    # 获取字段声明类型并转换
    field_info = type(current).model_fields.get(last)
    if field_info is not None:
        annotation = field_info.annotation
        try:
            converted = _coerce_value(value, annotation)
        except ValueError as e:
            raise ConfigError(f"值 '{value}' 无法转换为 {annotation}: {e}") from e
    else:
        converted = value

    setattr(current, last, converted)


def _unset_by_path(config: AppConfig, key_path: str) -> None:
    """将指定路径的配置重置为默认值。"""
    parts = key_path.split(".")
    current: Any = config
    for part in parts[:-1]:
        if hasattr(current, part):
            current = getattr(current, part)
        else:
            raise ConfigError(f"配置项 '{key_path}' 不存在")
    last = parts[-1]

    if not hasattr(current, last):
        raise ConfigError(f"配置项 '{key_path}' 不存在")

    field_info = type(current).model_fields.get(last)
    if field_info is not None and field_info.default is not None:
        setattr(current, last, field_info.default)
    elif field_info is not None and field_info.default_factory is not None:
        setattr(current, last, field_info.default_factory())
    else:
        setattr(current, last, None)


def _coerce_value(value: str, annotation: Any) -> Any:
    """将字符串值转换为目标类型。"""
    import types

    # 处理可选类型 (str | None 等)
    origin = getattr(annotation, "__origin__", None)
    if origin is types.UnionType or origin is getattr(__builtins__, "Union", None):
        args = getattr(annotation, "__args__", ())
        non_none = [a for a in args if a is not type(None)]  # noqa: E721
        if non_none:
            return _coerce_value(value, non_none[0])

    if annotation is int:
        return int(_strip_numeric_separators(value))
    if annotation is float:
        return float(_strip_numeric_separators(value))
    if annotation is bool:
        return value.lower() in ("true", "1", "yes", "on")
    if annotation is str:
        return value
    if annotation is Path:
        return Path(value)
    if isinstance(annotation, type) and issubclass(annotation, str):
        # Handle StrEnum and other str subclasses
        return annotation(value)

    return value


def _strip_numeric_separators(value: str) -> str:
    """移除数字中的千位分隔符（逗号、下划线）。"""
    return value.replace(",", "").replace("_", "")
