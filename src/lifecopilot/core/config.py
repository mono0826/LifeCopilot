"""Application configuration via pydantic-settings and .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# 项目根目录：src/lifecopilot/core/config.py -> parents[3]
PROJECT_ROOT = Path(__file__).resolve().parents[3]
CONFIG_DIR = PROJECT_ROOT / "config"
ENV_FILE = PROJECT_ROOT / ".env"


def _load_yaml(name: str) -> dict[str, Any]:
    path = CONFIG_DIR / name
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


class Settings(BaseSettings):
    """从环境变量 / .env 加载配置。LIFECOPILOT_ 前缀的项会自动映射。"""

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        env_prefix="LIFECOPILOT_",
        extra="ignore",
    )

    # --- Application ---
    env: str = "development"
    api_key: str = "dev-secret-key-change-me"
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = True

    # --- LLM ---
    llm_provider: str = "mock"
    embedding_provider: str = "mock"

    # --- OpenAI（无前缀，与常见 SDK 一致）---
    openai_api_key: str = Field(default="", validation_alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o", validation_alias="OPENAI_MODEL")
    openai_base_url: str = Field(default="", validation_alias="OPENAI_BASE_URL")

    # --- Qwen / DashScope ---
    qwen_api_key: str = Field(default="", validation_alias="QWEN_API_KEY")
    qwen_model: str = Field(default="qwen-plus", validation_alias="QWEN_MODEL")
    qwen_base_url: str = Field(
        default="https://dashscope.aliyuncs.com/compatible-mode/v1",
        validation_alias="QWEN_BASE_URL",
    )

    # --- Neo4j ---
    neo4j_uri: str = Field(default="bolt://localhost:7687", validation_alias="NEO4J_URI")
    neo4j_user: str = Field(default="neo4j", validation_alias="NEO4J_USER")
    neo4j_password: str = Field(default="lifecopilot", validation_alias="NEO4J_PASSWORD")
    neo4j_enabled: bool = Field(default=True, validation_alias="NEO4J_ENABLED")

    # --- Chroma ---
    chroma_host: str = Field(default="localhost", validation_alias="CHROMA_HOST")
    chroma_port: int = Field(default=8001, validation_alias="CHROMA_PORT")
    chroma_enabled: bool = Field(default=True, validation_alias="CHROMA_ENABLED")
    chroma_persist_dir: str = Field(default="./data/chroma", validation_alias="CHROMA_PERSIST_DIR")

    # --- External tool APIs ---
    weather_api_key: str = Field(default="", validation_alias="WEATHER_API_KEY")
    news_api_key: str = Field(default="", validation_alias="NEWS_API_KEY")
    maps_api_key: str = Field(default="", validation_alias="MAPS_API_KEY")
    nutrition_api_key: str = Field(default="", validation_alias="NUTRITION_API_KEY")

    # --- Web search ---
    web_search_enabled: bool = True

    @property
    def web_search_max_results(self) -> int:
        return int(self.yaml_config.get("web_search", {}).get("max_results", 5))

    @property
    def project_root(self) -> Path:
        return PROJECT_ROOT

    @property
    def is_development(self) -> bool:
        return self.env == "development"

    @property
    def app_name(self) -> str:
        return "LifeCopilot"

    @property
    def api_prefix(self) -> str:
        return "/api/v1"

    yaml_config: dict[str, Any] = Field(default_factory=dict, exclude=True)

    @property
    def agent_max_iterations(self) -> int:
        return int(self.yaml_config.get("agent", {}).get("max_iterations", 15))

    @property
    def agent_max_execution_time(self) -> float | None:
        val = self.yaml_config.get("agent", {}).get("max_execution_time")
        return float(val) if val is not None else None

    @property
    def agent_early_stopping_method(self) -> str:
        return str(self.yaml_config.get("agent", {}).get("early_stopping_method", "generate"))


@lru_cache
def get_settings() -> Settings:
    """返回单例配置（进程内缓存）。"""
    settings = Settings()
    settings.yaml_config = _load_yaml("settings.yaml")
    return settings


def reload_settings() -> Settings:
    """清除缓存并重新加载（主要用于测试）。"""
    get_settings.cache_clear()
    try:
        from lifecopilot.integrations.web_search import get_web_search_service

        get_web_search_service.cache_clear()
    except ImportError:
        pass
    return get_settings()
