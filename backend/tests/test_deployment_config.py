"""Tests verifying production deployment configuration, security headers, and Postgres URL handling."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings, normalize_database_url
from app.main import create_app


def test_normalize_database_url() -> None:
    assert normalize_database_url("sqlite:///./learnlens.db") == "sqlite:///./learnlens.db"
    assert (
        normalize_database_url("postgres://user:pass@host:5432/db?sslmode=require")
        == "postgresql+psycopg://user:pass@host:5432/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://user:pass@host:5432/db")
        == "postgresql+psycopg://user:pass@host:5432/db"
    )


def test_production_cors_strips_wildcard() -> None:
    prod = Settings(environment="production", cors_origins="*")
    assert prod.cors_origins_list == []

    prod_mixed = Settings(
        environment="production",
        cors_origins="https://learnlens.vercel.app, *, https://staging.example.com",
    )
    assert prod_mixed.cors_origins_list == [
        "https://learnlens.vercel.app",
        "https://staging.example.com",
    ]

    dev = Settings(environment="development", cors_origins="*")
    assert dev.cors_origins_list == ["*"]


def test_security_headers_and_prod_admin_fail_closed() -> None:
    prod_settings = Settings(
        environment="production",
        cors_origins="https://learnlens.vercel.app",
        admin_api_key="",
        auto_seed_curriculum=False,
    )
    app = create_app(prod_settings)
    app.dependency_overrides[get_settings] = lambda: prod_settings
    client = TestClient(app)

    health = client.get("/api/v1/health")
    assert health.headers.get("X-Content-Type-Options") == "nosniff"
    assert health.headers.get("X-Frame-Options") == "DENY"
    assert health.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"

    admin_res = client.get("/api/v1/admin/curriculum/import-history")
    assert admin_res.status_code == 503

    keyed_settings = Settings(
        environment="production",
        cors_origins="https://learnlens.vercel.app",
        admin_api_key="test-only-placeholder-key",
        auto_seed_curriculum=False,
    )
    app.dependency_overrides[get_settings] = lambda: keyed_settings
    assert client.get("/api/v1/admin/curriculum/import-history").status_code == 401
    assert (
        client.get(
            "/api/v1/admin/curriculum/import-history",
            headers={"X-Admin-API-Key": "wrong"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/admin/curriculum/import-history",
            headers={"X-Admin-API-Key": "test-only-placeholder-key"},
        ).status_code
        == 200
    )


def test_vercel_json_structure() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    vercel_json = json.loads((repo_root / "vercel.json").read_text(encoding="utf-8"))

    services = vercel_json["services"]
    assert services["frontend"]["root"] == "frontend"
    assert services["frontend"]["framework"] == "vite"
    assert services["backend"]["root"] == "backend"
    assert services["backend"]["entrypoint"] == "app.main:app"

    rewrites = vercel_json["rewrites"]
    assert rewrites[0]["source"] == "/api/(.*)"
    assert rewrites[0]["destination"] == {"service": "backend"}
    assert rewrites[1]["source"] == "/(.*)"
    assert rewrites[1]["destination"] == {"service": "frontend"}
    assert services["frontend"]["rewrites"] == [
        {"source": "/(.*)", "destination": "/index.html"}
    ]
