from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Runtime configuration loaded from environment variables or .env files.

    All variables use the JARVIS_ prefix. Secrets must stay server-side and
    are never returned to the browser.
    """

    model_config = SettingsConfigDict(
        env_prefix="JARVIS_",
        env_file=(str(PROJECT_ROOT / ".env"), str(PROJECT_ROOT / "backend" / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    log_level: str = "INFO"

    api_host: str = "127.0.0.1"
    api_port: int = 8001

    database_url: str = "sqlite:///./data/jarvis.db"

    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = ""
    ollama_timeout_seconds: float = 120.0

    agent_max_tool_calls: int = 5
    agent_max_iterations: int = 4

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional cloud configuration is present for schema compatibility only.
    # No cloud adapter is implemented in Phase 1; it is never selected silently.
    cloud_provider: str = ""
    cloud_api_key: str = ""

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
