from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
_PRODUCTION_ENVS = {"production", "prod"}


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

    # Authentication and server-side session cookies (Phase 3.4).
    # Secure is always enforced when env is production; in development it can
    # be explicitly enabled for local HTTPS testing.
    session_lifetime_seconds: int = Field(default=86400, ge=60, le=2_592_000)
    session_cookie_secure: bool | None = None
    session_cookie_path: str = "/api"

    # Deliberate one-time owner bootstrap secret. Never logged or exposed. When
    # empty, first-owner bootstrap fails closed (HTTP 503).
    bootstrap_token: str = Field(default="", repr=False)
    auth_login_rate_limit: int = Field(default=5, ge=1, le=1000)
    auth_setup_rate_limit: int = Field(default=3, ge=1, le=100)
    auth_rate_limit_window_seconds: int = Field(default=60, ge=1, le=3600)

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Optional cloud configuration is present for schema compatibility only.
    # No cloud adapter is implemented in Phase 1; it is never selected silently.
    cloud_provider: str = ""
    cloud_api_key: str = ""

    # DAYMARK connector (Phase 3.3). The encryption key is server-side only and
    # must never be exposed to the browser, logs, or API responses. When unset
    # or invalid the connector fails closed and refuses to store credentials.
    daymark_api_base_url: str = "http://127.0.0.1:8000"
    daymark_credential_encryption_key: str = Field(default="", repr=False)
    daymark_connect_timeout_seconds: float = Field(default=5.0, gt=0, le=60)
    daymark_request_timeout_seconds: float = Field(default=10.0, gt=0, le=120)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.env.strip().lower() in _PRODUCTION_ENVS

    @property
    def effective_session_cookie_secure(self) -> bool:
        # Production deployments never downgrade to a non-Secure session cookie.
        if self.is_production:
            return True
        return bool(self.session_cookie_secure)


@lru_cache
def get_settings() -> Settings:
    return Settings()
