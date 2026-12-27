"""Security dependencies for protecting administrative endpoints."""

from __future__ import annotations

import secrets

from fastapi import Depends, Header, HTTPException, status

from app.core.config import Settings, get_settings


def require_admin_access(
    x_admin_api_key: str | None = Header(default=None, alias="X-Admin-API-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect /api/v1/admin/* routes with a constant-time API key check.

    Behaviour:
    - If ADMIN_API_KEY is configured: always require a matching X-Admin-API-Key header.
    - If ADMIN_API_KEY is empty:
      - In development/test: allow local single-teacher workflow.
      - In any other environment (staging/production): fail closed (HTTP 503).
    """
    configured_key = (settings.admin_api_key or "").strip()
    env_name = settings.environment.strip().lower()

    if not configured_key:
        if env_name in {"development", "dev", "local", "test"}:
            return
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Administrative curriculum endpoints are locked until ADMIN_API_KEY "
                "is configured on the server."
            ),
        )

    provided = (x_admin_api_key or "").strip()
    if not provided or not secrets.compare_digest(provided, configured_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Valid admin authorization is required for this curriculum action.",
        )
