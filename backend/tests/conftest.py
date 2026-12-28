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
from app.services.auth_service import create_user_session, register_teacher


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
        cookie_secure_override=False,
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
def db_session_factory(test_engine):
    return sessionmaker(
        bind=test_engine,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
    )


def _build_app(test_settings: Settings, db_session_factory):
    def override_get_db() -> Generator[Session, None, None]:
        db = db_session_factory()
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
    return app


@pytest.fixture()
def anon_client(test_settings: Settings, db_session_factory) -> Generator[TestClient, None, None]:
    """Unauthenticated TestClient with no cookies or CSRF headers."""
    app = _build_app(test_settings, db_session_factory)
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def client(test_settings: Settings, db_session_factory) -> Generator[TestClient, None, None]:
    """Authenticated TEACHER TestClient using real HttpOnly session cookie and CSRF header."""
    with db_session_factory() as db:
        teacher = register_teacher(
            db,
            full_name="Test Teacher",
            email="teacher@learnlens.test",
            password="Password123!",
        )
        session_row, raw_token = create_user_session(db, teacher, test_settings)

    app = _build_app(test_settings, db_session_factory)
    with TestClient(app) as test_client:
        test_client.cookies.set(test_settings.session_cookie_name, raw_token)
        test_client.cookies.set(test_settings.csrf_cookie_name, session_row.csrf_token)
        test_client.headers.update({"X-CSRF-Token": session_row.csrf_token})
        yield test_client
    app.dependency_overrides.clear()
