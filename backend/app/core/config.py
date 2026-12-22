"""Application configuration loaded from environment variables (NFR-PO-02, NFR-S-03)."""

from functools import lru_cache
from typing import Literal

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings read from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["local", "ci", "production"] = "local"
    log_level: str = "info"
    frontend_url: str = "http://localhost:3000"
    api_url: str = "http://localhost:8000"
    cookie_domain: str = ""
    session_secret: str = "change-me"
    dev_login_enabled: bool = False
    google_client_id: str = ""
    google_client_secret: str = ""
    database_url: str = "postgresql+asyncpg://app:app@db:5432/app"
    database_admin_url: str = ""
    redis_url: str = "redis://redis:6379/0"
    s3_endpoint: str = "http://seaweedfs:8333"
    s3_public_endpoint: str = "http://localhost:8333"
    s3_access_key: str = ""
    s3_secret_key: str = ""
    s3_bucket: str = "app"
    langfuse_host: str = ""
    langfuse_public_key: str = ""
    langfuse_secret_key: str = ""
    reranker_timeout_ms: int = 120

    @model_validator(mode="after")
    def _validate_production_secrets(self) -> "Settings":
        if self.app_env == "production" and (
            not self.session_secret or self.session_secret == "change-me"
        ):
            raise ValueError("SESSION_SECRET must be set to a strong value in production")
        return self


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
