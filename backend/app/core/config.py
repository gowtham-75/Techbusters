"""Environment-driven configuration. All secrets come from server-side env vars only."""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BACKEND_DIR.parent
DATA_DIR = BACKEND_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Sandesh Saathi API"
    app_version: str = "1.0.0"
    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"

    # Persistence
    database_url: str = f"sqlite:///{(DATA_DIR / 'sandesh_saathi.db').as_posix()}"
    checkpoint_backend: Literal["sqlite", "memory"] = "sqlite"
    checkpoint_sqlite_path: str = str(DATA_DIR / "checkpoints.db")

    # LLM provider (mock works without any credentials)
    llm_provider: Literal["mock", "gemini"] = "mock"
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-2.5-flash"
    llm_timeout_seconds: float = 20.0

    # URL reputation provider
    url_reputation_provider: Literal["mock", "google_web_risk"] = "mock"
    google_web_risk_api_key: SecretStr | None = None
    url_reputation_timeout_seconds: float = 4.0
    url_reputation_cache_ttl_seconds: int = 900

    # HTTP
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    max_request_bytes: int = 32_768
    rate_limit_per_minute: int = 240
    static_dir: str | None = Field(default=None, description="Built frontend directory served by FastAPI")

    # Workflow / demo
    demo_now: datetime = datetime.fromisoformat("2025-12-11T10:48:00+05:30")
    approval_ttl_seconds: int = 600
    tool_timeout_seconds: float = 10.0

    @field_validator("demo_now")
    @classmethod
    def _require_tz(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            raise ValueError("DEMO_NOW must include a UTC offset, e.g. 2025-12-11T10:48:00+05:30")
        return value

    @model_validator(mode="after")
    def _validate_production(self) -> Settings:
        if self.environment == "production" and "*" in self.cors_origin_list:
            raise ValueError("Wildcard CORS is not allowed in production")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def gemini_enabled(self) -> bool:
        return self.llm_provider == "gemini" and bool(self.gemini_api_key and self.gemini_api_key.get_secret_value())

    @property
    def web_risk_enabled(self) -> bool:
        return self.url_reputation_provider == "google_web_risk" and bool(
            self.google_web_risk_api_key and self.google_web_risk_api_key.get_secret_value()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
