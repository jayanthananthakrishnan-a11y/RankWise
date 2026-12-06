"""Async SQLAlchemy engine, session management, and pgvector initialization."""

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.pool import NullPool

from app.config import Settings, get_settings


class Base(DeclarativeBase):
    """Declarative base for all Rankwise SQLAlchemy ORM models."""


def build_async_engine(settings: Settings | None = None) -> AsyncEngine:
    """Create an AsyncEngine configured for PostgreSQL/Supabase or local SQLite."""
    cfg = settings or get_settings()
    url = cfg.async_database_url
    kwargs: dict[str, Any] = {
        "echo": cfg.sql_echo,
        "pool_pre_ping": True,
    }

    if cfg.is_postgres:
        connect_args: dict[str, Any] = {}
        # Supabase PgBouncer transaction mode (port 6543) requires disabling asyncpg statement cache
        if cfg.is_supabase_pooler:
            connect_args["statement_cache_size"] = 0
            kwargs["poolclass"] = NullPool
        kwargs["connect_args"] = connect_args
    else:
        kwargs["connect_args"] = {"check_same_thread": False}

    return create_async_engine(url, **kwargs)


_settings = get_settings()
engine: AsyncEngine = build_async_engine(_settings)
async_session_factory = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency yielding an async database session."""
    async with async_session_factory() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """Initialize PostgreSQL extensions (pg_trgm/pgvector), tables, and search indexes."""
    eng = target_engine or engine
    # Import models so metadata is fully populated before create_all
    from app import models as _models  # noqa: F401

    async with eng.begin() as conn:
        if eng.dialect.name == "postgresql":
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
            try:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
            except Exception:
                # Vector extension is optional when running purely deterministic mode
                pass
        await conn.run_sync(Base.metadata.create_all)

        # Idempotently add search_tags column on existing databases (SQLite & PostgreSQL)
        if eng.dialect.name == "sqlite":
            cols = (await conn.execute(text("PRAGMA table_info(products)"))).fetchall()
            col_names = {row[1] for row in cols}
            if "search_tags" not in col_names:
                await conn.execute(text("ALTER TABLE products ADD COLUMN search_tags JSON"))
        elif eng.dialect.name == "postgresql":
            await conn.execute(
                text("ALTER TABLE products ADD COLUMN IF NOT EXISTS search_tags JSONB")
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_products_name_trgm "
                    "ON products USING gin (name gin_trgm_ops)"
                )
            )
            await conn.execute(
                text(
                    "CREATE INDEX IF NOT EXISTS ix_products_search_tags_gin "
                    "ON products USING gin (search_tags)"
                )
            )


async def check_db_health(session: AsyncSession) -> dict[str, Any]:
    """Execute SELECT 1 and inspect pg_trgm / pgvector status when running on PostgreSQL."""
    await session.execute(text("SELECT 1"))
    dialect = session.bind.dialect.name if session.bind is not None else "unknown"
    pgvector_enabled: bool | None = None
    pg_trgm_enabled: bool | None = None

    if dialect == "postgresql":
        res = await session.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector')")
        )
        pgvector_enabled = bool(res.scalar())
        trgm_res = await session.execute(
            text("SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'pg_trgm')")
        )
        pg_trgm_enabled = bool(trgm_res.scalar())

    return {
        "database": "connected",
        "dialect": dialect,
        "pgvector_enabled": pgvector_enabled,
        "pg_trgm_enabled": pg_trgm_enabled,
    }
