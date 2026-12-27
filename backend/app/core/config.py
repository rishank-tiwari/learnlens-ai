"""Application configuration loaded from environment variables."""

from functools import lru_cache
import json

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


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
    # Switch DATABASE_URL to PostgreSQL (e.g. postgresql+psycopg://...) when ready.
    database_url: str = Field(default="sqlite:///./learnlens.db")
    db_echo: bool = Field(default=False)
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)

    # Local Question Generation Engine settings (offline-capable, no external API keys).
    generator_version: str = Field(default="universal-engine-v1.0.0")
    generator_max_attempts_multiplier: int = Field(default=12, ge=3, le=50)
    auto_seed_curriculum: bool = Field(default=True)
    # Optional in local development; REQUIRED in staging/production to protect /api/v1/admin/*
    admin_api_key: str | None = Field(default=None)

    @property
    def is_sqlite(self) -> bool:
        """Return True when the configured database uses SQLite."""
        return self.database_url.strip().lower().startswith("sqlite")

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse CORS_ORIGINS from a comma-separated string or JSON array."""
        raw = self.cors_origins.strip()
        if not raw:
            return []
        if raw.startswith("["):
            parsed = json.loads(raw)
            if isinstance(parsed, list):
                return [str(origin).strip() for origin in parsed if str(origin).strip()]
        return [origin.strip() for origin in raw.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
