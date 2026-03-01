"""
Global settings – loaded once from .env / environment variables.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_PROJECT_ROOT = Path(__file__).resolve().parent.parent

# 阿里千问 DashScope OpenAI-compatible endpoint
DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


class LLMSettings(BaseSettings):
    """Primary LLM configuration."""

    model_config = SettingsConfigDict(env_prefix="LLM_", env_file=".env", extra="ignore")

    provider: str = "qwen"
    model: str = "qwen-plus"
    api_key: str = ""
    base_url: str = ""
    temperature: float = 0.3
    max_tokens: int = 4096

    # Secondary (cheaper) model for bulk / embedding tasks
    secondary_provider: str = ""
    secondary_model: str = "qwen-turbo"
    secondary_api_key: str = ""

    @model_validator(mode="after")
    def _resolve_dashscope_key(self) -> "LLMSettings":
        """If provider is qwen/dashscope, auto-fill api_key from DASHSCOPE_API_KEY."""
        is_qwen = self.provider.lower() in ("qwen", "dashscope")

        # 1) Sanitize any provided api_key (strip comments, whitespace)
        if self.api_key:
            v = str(self.api_key).strip()
            # If someone accidentally set a commented string like:
            #   LLM_API_KEY=# 可留空，将自动读取系统环境变量 DASHSCOPE_API_KEY
            # then treat text after '#' as a comment and strip it.
            if "#" in v:
                v = v.split("#", 1)[0].strip()
            # If sanitized value is empty, reset to empty string
            self.api_key = v

        # 2) api_key: 优先使用 LLM_API_KEY，其次读取系统环境变量 DASHSCOPE_API_KEY
        if not self.api_key and is_qwen:
            self.api_key = os.environ.get("DASHSCOPE_API_KEY", "")

        # 3) base_url: sanitize & 千问时自动填充 DashScope endpoint
        if self.base_url:
            b = str(self.base_url).strip()
            if "#" in b:
                b = b.split("#", 1)[0].strip()
            self.base_url = b

        if (not self.base_url or not str(self.base_url).lower().startswith("http")) and is_qwen:
            # ensure a proper URL for DashScope
            self.base_url = DASHSCOPE_BASE_URL

        # 3) secondary_api_key: sanitize and回退到主 api_key
        if self.secondary_api_key:
            s = str(self.secondary_api_key).strip()
            if "#" in s:
                s = s.split("#", 1)[0].strip()
            self.secondary_api_key = s

        if not self.secondary_api_key:
            self.secondary_api_key = self.api_key

        return self


class OutputSettings(BaseSettings):
    """Output & language preferences."""

    model_config = SettingsConfigDict(env_prefix="OUTPUT_", env_file=".env", extra="ignore")

    dir: str = str(_PROJECT_ROOT / "output")
    language: str = "中文"


class DailyPushSettings(BaseSettings):
    """Daily innovation push configuration."""

    model_config = SettingsConfigDict(env_prefix="DAILY_PUSH_", env_file=".env", extra="ignore")

    enabled: bool = True
    time: str = "08:00"
    count: int = 20


class APISettings(BaseSettings):
    """Web API / channel gateway settings."""

    model_config = SettingsConfigDict(env_prefix="API_", env_file=".env", extra="ignore")

    host: str = "0.0.0.0"
    port: int = 8000


class Settings(BaseSettings):
    """Aggregate root of all settings."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm: LLMSettings = Field(default_factory=LLMSettings)
    output: OutputSettings = Field(default_factory=OutputSettings)
    daily_push: DailyPushSettings = Field(default_factory=DailyPushSettings)
    api: APISettings = Field(default_factory=APISettings)

    @property
    def project_root(self) -> Path:
        return _PROJECT_ROOT

    @property
    def output_path(self) -> Path:
        p = Path(self.output.dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


# Singleton
_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
