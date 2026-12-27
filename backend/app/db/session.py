"""Database engine and session configuration.

Configured for SQLite during local development with enforced foreign keys,
and tuned for managed PostgreSQL (including serverless Vercel Functions) via DATABASE_URL.
"""

from collections.abc import Generator
import logging
from typing import Any

from sqlalchemy import Engine, create_engine, event, pool, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Ensure SQLite enforces foreign key constraints on every connection."""
    cursor = dbapi_connection.cursor()
    try:
        cursor.execute("PRAGMA foreign_keys=ON")
    finally:
        cursor.close()


def build_engine(settings: Settings) -> Engine:
    """Create a SQLAlchemy engine tuned for the configured database backend."""
    db_url = settings.normalized_database_url
    engine_kwargs: dict[str, Any] = {
        "echo": settings.db_echo,
        "pool_pre_ping": True,
    }

    if settings.is_sqlite:
        if settings.is_vercel:
            logger.warning(
                "SQLite is configured while running on Vercel. Vercel filesystems are "
                "ephemeral; set DATABASE_URL to a managed PostgreSQL database for production."
            )
        engine_kwargs["connect_args"] = {"check_same_thread": False}
    elif settings.db_use_null_pool:
        engine_kwargs["poolclass"] = pool.NullPool
        if settings.is_postgres:
            engine_kwargs["connect_args"] = {"connect_timeout": 10}
    else:
        if settings.is_vercel:
            engine_kwargs["pool_size"] = min(settings.db_pool_size, 2)
            engine_kwargs["max_overflow"] = min(settings.db_max_overflow, 3)
        else:
            engine_kwargs["pool_size"] = settings.db_pool_size
            engine_kwargs["max_overflow"] = settings.db_max_overflow
        engine_kwargs["pool_recycle"] = 300
        if settings.is_postgres:
            engine_kwargs["connect_args"] = {"connect_timeout": 10}

    db_engine = create_engine(db_url, **engine_kwargs)

    if settings.is_sqlite:
        event.listen(db_engine, "connect", _enable_sqlite_foreign_keys)

    return db_engine


_settings = get_settings()
engine: Engine = build_engine(_settings)
SessionLocal = sessionmaker(
    bind=engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provide a database session per request with rollback safety on errors."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection(db: Session) -> bool:
    """Verify database reachability using a lightweight query."""
    try:
        db.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError as exc:
        logger.warning("Database connectivity check failed: %s", type(exc).__name__)
        return False
