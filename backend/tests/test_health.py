"""Automated tests for the health-check endpoint."""

import pytest
from fastapi.testclient import TestClient

from app.api.v1 import health as health_module
from app.core.config import Settings


def test_health_check_returns_operational_status(client: TestClient) -> None:
    """GET /api/v1/health should return 200 and confirm DB connectivity."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "status": "ok",
        "service": "LearnLens AI API",
        "version": "0.1.0",
        "environment": "test",
        "database": "connected",
    }


def test_health_check_reports_degraded_when_db_unreachable(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GET /api/v1/health should return 503 when database check fails."""
    monkeypatch.setattr(health_module, "check_database_connection", lambda _db: False)

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"] == "unreachable"


def test_settings_parse_cors_origins_formats() -> None:
    """Settings should parse both comma-separated strings and JSON arrays."""
    csv_settings = Settings(
        cors_origins="http://localhost:5173, http://127.0.0.1:5173"
    )
    assert csv_settings.cors_origins_list == [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    json_settings = Settings(
        cors_origins='["http://localhost:5173","https://app.example.com"]'
    )
    assert json_settings.cors_origins_list == [
        "http://localhost:5173",
        "https://app.example.com",
    ]


def test_settings_detect_sqlite_vs_postgresql() -> None:
    """Database dialect helper should distinguish SQLite from PostgreSQL."""
    sqlite_settings = Settings(database_url="sqlite:///./learnlens.db")
    postgres_settings = Settings(
        database_url="postgresql+psycopg://user:pass@localhost:5432/learnlens"
    )

    assert sqlite_settings.is_sqlite is True
    assert postgres_settings.is_sqlite is False