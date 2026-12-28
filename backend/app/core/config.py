"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json
import os

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(url: str) -> str:
    """Normalize PostgreSQL URLs to use psycopg v3 when no driver is specified."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


class Settings(BaseSettings):
    """Typed application settings for LearnLens AI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = Field(default="LearnLens AI API")
    app_version: str = Field(default="0.2.0")
    environment: str = Field(default="development")
    debug: bool = Field(default=False)

    api_v1_prefix: str = Field(default="/api/v1")
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )
    log_level: str = Field(default="INFO")

    # Local development defaults to SQLite.
    # Set DATABASE_URL to PostgreSQL (postgres://, postgresql://, or postgresql+psycopg://) in production.
    database_url: str = Field(default="sqlite:///./learnlens.db")
    db_echo: bool = Field(default=False)
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)
    db_use_null_pool: bool = Field(default=False)

    # Local Question Generation Engine settings (offline-capable, no external API keys).
    generator_version: str = Field(default="universal-engine-v1.0.0")
    generator_max_attempts_multiplier: int = Field(default=12, ge=3, le=50)
    auto_seed_curriculum: bool = Field(default=True)
    # Optional in local development; REQUIRED in staging/production to protect /api/v1/admin/*
    admin_api_key: str | None = Field(default=None)

    # Authentication & session settings (opaque HttpOnly cookies + CSRF token).
    session_cookie_name: str = Field(default="ll_session")
    csrf_cookie_name: str = Field(default="ll_csrf")
    session_ttl_hours: int = Field(default=24, ge=1, le=720)
    login_rate_window_minutes: int = Field(default=15, ge=1, le=120)
    login_max_attempts_per_email: int = Field(default=8, ge=3, le=50)
    login_max_attempts_per_ip: int = Field(default=25, ge=5, le=200)
    cookie_secure_override: bool | None = Field(default=None)

    @property
    def normalized_database_url(self) -> str:
        """Return DATABASE_URL normalized for the installed SQLAlchemy drivers."""
        return normalize_database_url(self.database_url)

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database uses SQLite."""
        return self.normalized_database_url.lower().startswith("sqlite")

    @property
    def is_postgres(self) -> bool:
        """Return True when the configured database uses PostgreSQL."""
        lower = self.normalized_database_url.lower()
        return lower.startswith("postgresql") or lower.startswith("postgres")

    @property
    def is_development(self) -> bool:
        """Return True for local development/test environments."""
        return self.environment.strip().lower() in {"development", "dev", "local", "test"}

    @property
    def is_vercel(self) -> bool:
        """Return True when running inside Vercel Functions."""
        return os.environ.get("VERCEL") == "1"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS_ORIGINS from a comma-separated string or JSON array.

        Wildcard origins ('*') are stripped outside local development/test to
        prevent unsafe credentialed cross-origin requests in production.
        """
        raw = self.cors_origins.strip()
        if not raw:
            return []
        items: list[str]
        if raw.startswith("["):
            parsed = json.loads(raw)
            items = (
                [str(origin).strip() for origin in parsed if str(origin).strip()]
                if isinstance(parsed, list)
                else []
            )
        else:
            items = [origin.strip() for origin in raw.split(",") if origin.strip()]

        if not self.is_development:
            items = [origin for origin in items if origin != "*"]
        return items


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
