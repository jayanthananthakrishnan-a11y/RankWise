"""Application configuration and environment settings for Rankwise."""

from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Application
    app_name: str = "Rankwise API"
    app_version: str = "0.2.0"
    app_env: Literal["development", "staging", "production", "test"] = "development"
    debug: bool = True
    sql_echo: bool = False
    api_v1_prefix: str = "/api/v1"
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:8081",
            "http://localhost:8085",
            "http://localhost:19006",
            "http://localhost:3000",
        ],
        validation_alias=AliasChoices("ALLOWED_ORIGINS", "CORS_ORIGINS"),
    )

    # Database (PostgreSQL + pg_trgm in prod; SQLite async supported for local/tests)
    database_url: str = "sqlite+aiosqlite:///./rankwise_local.db"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def parse_allowed_origins(cls, value: str | list[str]) -> list[str]:
        if isinstance(value, str):
            raw = value.strip()
            if raw.startswith("["):
                import json

                return list(json.loads(raw))
            return [item.strip() for item in raw.split(",") if item.strip()]
        return value

    @property
    def async_database_url(self) -> str:
        """Return an async SQLAlchemy URL normalized for asyncpg or aiosqlite."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = "postgresql+asyncpg://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+asyncpg://" + url[len("postgresql://") :]
        elif url.startswith("postgresql+psycopg2://"):
            url = "postgresql+asyncpg://" + url[len("postgresql+psycopg2://") :]
        elif url.startswith("sqlite:///") and not url.startswith("sqlite+aiosqlite:///"):
            url = "sqlite+aiosqlite:///" + url[len("sqlite:///") :]
        return url

    @property
    def sync_database_url(self) -> str:
        """Return a synchronous SQLAlchemy URL for Alembic migrations."""
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            url = "postgresql+psycopg2://" + url[len("postgres://") :]
        elif url.startswith("postgresql://"):
            url = "postgresql+psycopg2://" + url[len("postgresql://") :]
        elif url.startswith("postgresql+asyncpg://"):
            url = "postgresql+psycopg2://" + url[len("postgresql+asyncpg://") :]
        elif url.startswith("sqlite+aiosqlite:///"):
            url = "sqlite:///" + url[len("sqlite+aiosqlite:///") :]
        return url

    @property
    def is_postgres(self) -> bool:
        """True when configured database is PostgreSQL."""
        return self.async_database_url.startswith("postgresql+")

    @property
    def is_supabase_pooler(self) -> bool:
        """Detect Supabase PgBouncer transaction pooler connections."""
        url = self.async_database_url.lower()
        return "pooler.supabase.com" in url or ":6543/" in url


@lru_cache
def get_settings() -> Settings:
    """Cached Settings singleton."""
    return Settings()
