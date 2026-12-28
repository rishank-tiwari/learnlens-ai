"""Security primitives: Argon2id password hashing, HttpOnly cookie sessions, CSRF, RBAC, and ADMIN_API_KEY."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import re
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, Header, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError, ValidationAppError
from app.db.session import get_db
from app.models.user import ROLE_ADMIN, User, UserSession

_PASSWORD_HASHER = PasswordHasher()
# Precomputed dummy Argon2id hash to equalize timing when login email does not exist.
_DUMMY_PASSWORD_HASH = _PASSWORD_HASHER.hash(secrets.token_urlsafe(32))
_SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def validate_password_strength(password: str) -> None:
    """Enforce strong, teacher-friendly password requirements."""
    if len(password) < 8:
        raise ValidationAppError("Password must be at least 8 characters long.")
    if len(password) > 128:
        raise ValidationAppError("Password must be 128 characters or fewer.")
    if not re.search(r"[A-Za-z]", password):
        raise ValidationAppError("Password must include at least one letter.")
    if not re.search(r"\d", password):
        raise ValidationAppError("Password must include at least one number.")


def hash_password(password: str) -> str:
    return _PASSWORD_HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _PASSWORD_HASHER.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(password: str) -> None:
    verify_password(_DUMMY_PASSWORD_HASH, password)


def needs_password_rehash(password_hash: str) -> bool:
    try:
        return _PASSWORD_HASHER.check_needs_rehash(password_hash)
    except (InvalidHashError, VerificationError):
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(24)


def hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _should_use_secure_cookie(request: Request, settings: Settings) -> bool:
    if settings.cookie_secure_override is not None:
        return settings.cookie_secure_override
    if not settings.is_development:
        return True
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "").lower()
    return proto == "https"


def set_auth_cookies(
    response: Response,
    request: Request,
    settings: Settings,
    *,
    raw_session_token: str,
    csrf_token: str,
) -> None:
    max_age = settings.session_ttl_hours * 3600
    secure = _should_use_secure_cookie(request, settings)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_session_token,
        max_age=max_age,
        httponly=True,
        secure=secure,
        samesite="lax",
        path="/",
    )
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=secure,
        samesite="lax",
        path="/",
    )


def clear_auth_cookies(response: Response, request: Request, settings: Settings) -> None:
    secure = _should_use_secure_cookie(request, settings)
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        secure=secure,
        samesite="lax",
    )
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        path="/",
        httponly=False,
        secure=secure,
        samesite="lax",
    )


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_active_session(
    request: Request,
    db: Session,
    settings: Settings,
) -> UserSession:
    raw_token = (request.cookies.get(settings.session_cookie_name) or "").strip()
    if not raw_token:
        raise UnauthorizedError("Please sign in to continue.")

    token_hash = hash_session_token(raw_token)
    session_row = db.scalar(
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(UserSession.token_hash == token_hash)
    )
    if not session_row or session_row.revoked_at is not None:
        raise UnauthorizedError("Your session has ended. Please sign in again.")

    now = datetime.now(timezone.utc)
    if _as_utc(session_row.expires_at) <= now:
        session_row.revoked_at = now
        db.commit()
        raise UnauthorizedError("Your session expired. Please sign in again.")

    if not session_row.user or not session_row.user.is_active:
        raise ForbiddenError("This account has been deactivated. Contact an administrator.")

    # CSRF check for state-changing requests authenticated by cookies.
    if request.method.upper() not in _SAFE_METHODS:
        csrf_header = (request.headers.get("X-CSRF-Token") or "").strip()
        if not csrf_header or not secrets.compare_digest(csrf_header, session_row.csrf_token):
            raise ForbiddenError("Security check failed. Please refresh the page and try again.")

    return session_row


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserSession:
    return get_active_session(request, db, settings)


def get_current_user(
    session_row: UserSession = Depends(get_current_session),
) -> User:
    return session_row.user


def require_admin_user(
    current_user: User = Depends(get_current_user),
) -> User:
    if current_user.role != ROLE_ADMIN:
        raise ForbiddenError("Administrator permission is required for this action.")
    return current_user


def extract_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return str(request.client.host)[:64]
    return "unknown"


def require_admin_access(
    x_admin_api_key: str | None = Header(default=None, alias="X-Admin-API-Key"),
    settings: Settings = Depends(get_settings),
) -> None:
    """Protect /api/v1/admin/curriculum/* routes with a constant-time ADMIN_API_KEY check."""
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
