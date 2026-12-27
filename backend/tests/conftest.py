"""Shared pytest fixtures using an isolated temporary SQLite database file."""

from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import _enable_sqlite_foreign_keys, get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture()
def temp_db_path(tmp_path: Path) -> Path:
    """Return a unique temporary SQLite file path per test."""
    return tmp_path / "test_learnlens.db"


@pytest.fixture()
def test_settings(temp_db_path: Path) -> Settings:
    """Provide deterministic settings pointed at the temporary test database."""
    return Settings(
        app_name="LearnLens AI API",
        app_version="0.1.0",
        environment="test",
        debug=False,
        database_url=f"sqlite:///{temp_db_path.as_posix()}",
        cors_origins="http://localhost:5173",
    )


@pytest.fixture()
def test_engine(test_settings: Settings):
    """Create a schema-initialized engine with enforced SQLite foreign keys."""
    engine = create_engine(
        test_settings.database_url,
        connect_args={"check_same_thread": False},
    )
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def client(test_settings: Settings, test_engine) -> Generator[TestClient, None, None]:
    """Yield a FastAPI TestClient wired to the isolated temporary database."""
    TestingSessionLocal = sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    app = create_app(settings=test_settings)
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()