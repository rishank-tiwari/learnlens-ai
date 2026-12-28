"""Business logic for user registration, authentication, sessions, and ownership assignment."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    TooManyRequestsError,
    UnauthorizedError,
    ValidationAppError,
)
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_password,
    hash_session_token,
    needs_password_rehash,
    normalize_email,
    validate_password_strength,
    verify_dummy_password,
    verify_password,
)
from app.models.assessment import Assessment
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.user import ROLE_ADMIN, ROLE_TEACHER, LoginAttempt, User, UserSession

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _validate_email(raw_email: str) -> str:
    email = normalize_email(raw_email)
    if not _EMAIL_RE.match(email):
        raise ValidationAppError("Please enter a valid email address.")
    return email


def _check_brute_force(db: Session, email: str, ip_address: str, settings: Settings) -> None:
    since = _utc_now() - timedelta(minutes=settings.login_rate_window_minutes)
    email_fails = int(
        db.scalar(
            select(func.count(LoginAttempt.id)).where(
                LoginAttempt.email == email,
                LoginAttempt.succeeded.is_(False),
                LoginAttempt.attempted_at >= since,
            )
        )
        or 0
    )
    if email_fails >= settings.login_max_attempts_per_email:
        raise TooManyRequestsError(
            "Too many unsuccessful sign-in attempts for this account. "
            f"Please wait up to {settings.login_rate_window_minutes} minutes and try again."
        )

    if ip_address and ip_address != "unknown":
        ip_fails = int(
            db.scalar(
                select(func.count(LoginAttempt.id)).where(
                    LoginAttempt.ip_address == ip_address,
                    LoginAttempt.succeeded.is_(False),
                    LoginAttempt.attempted_at >= since,
                )
            )
            or 0
        )
        if ip_fails >= settings.login_max_attempts_per_ip:
            raise TooManyRequestsError(
                "Too many sign-in attempts from this network. Please wait a few minutes and try again."
            )


def _record_login_attempt(db: Session, email: str, ip_address: str, succeeded: bool) -> None:
    db.add(
        LoginAttempt(
            email=email,
            ip_address=ip_address,
            succeeded=succeeded,
            attempted_at=_utc_now(),
        )
    )
    db.commit()


def create_user_session(
    db: Session,
    user: User,
    settings: Settings,
    *,
    user_agent: str | None = None,
) -> tuple[UserSession, str]:
    now = _utc_now()
    raw_token = generate_session_token()
    csrf_token = generate_csrf_token()
    expires_at = now + timedelta(hours=settings.session_ttl_hours)

    session_row = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        csrf_token=csrf_token,
        user_agent=(user_agent or "").strip()[:255] or None,
        expires_at=expires_at,
        created_at=now,
        last_seen_at=now,
    )
    db.add(session_row)
    db.commit()
    db.refresh(session_row)
    return session_row, raw_token


def register_teacher(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> User:
    """Register a new TEACHER account. Public registration can never grant ADMIN."""
    clean_name = full_name.strip()
    if len(clean_name) < 2:
        raise ValidationAppError("Please enter your full name (at least 2 characters).")
    clean_email = _validate_email(email)
    validate_password_strength(password)

    existing = db.scalar(select(User.id).where(User.email == clean_email))
    if existing:
        raise ConflictError("An account with this email already exists. Please sign in instead.")

    user = User(
        full_name=clean_name,
        email=clean_email,
        password_hash=hash_password(password),
        role=ROLE_TEACHER,
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "An account with this email already exists. Please sign in instead."
        ) from exc
    db.refresh(user)
    return user


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    ip_address: str,
    settings: Settings,
) -> User:
    clean_email = normalize_email(email)
    _check_brute_force(db, clean_email, ip_address, settings)

    user = db.scalar(select(User).where(User.email == clean_email))
    if not user:
        verify_dummy_password(password)
        _record_login_attempt(db, clean_email, ip_address, succeeded=False)
        raise UnauthorizedError("Incorrect email or password.")

    if not verify_password(user.password_hash, password):
        _record_login_attempt(db, clean_email, ip_address, succeeded=False)
        raise UnauthorizedError("Incorrect email or password.")

    if not user.is_active:
        _record_login_attempt(db, clean_email, ip_address, succeeded=False)
        raise ForbiddenError("This account has been deactivated. Contact an administrator.")

    if needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(password)

    _record_login_attempt(db, clean_email, ip_address, succeeded=True)
    db.refresh(user)
    return user


def revoke_session(db: Session, raw_session_token: str | None) -> None:
    if not raw_session_token:
        return
    token_hash = hash_session_token(raw_session_token.strip())
    session_row = db.scalar(select(UserSession).where(UserSession.token_hash == token_hash))
    if session_row and session_row.revoked_at is None:
        session_row.revoked_at = _utc_now()
        db.commit()


def revoke_all_user_sessions(
    db: Session,
    user_id: str,
    *,
    exclude_session_id: str | None = None,
) -> int:
    stmt = (
        update(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .values(revoked_at=_utc_now())
    )
    if exclude_session_id:
        stmt = stmt.where(UserSession.id != exclude_session_id)
    res = db.execute(stmt)
    db.commit()
    return int(res.rowcount or 0)


def update_profile(db: Session, user: User, *, full_name: str) -> User:
    clean_name = full_name.strip()
    if len(clean_name) < 2:
        raise ValidationAppError("Please enter your full name (at least 2 characters).")
    user.full_name = clean_name
    db.commit()
    db.refresh(user)
    return user


def change_password(
    db: Session,
    user: User,
    current_session: UserSession,
    *,
    current_password: str,
    new_password: str,
    settings: Settings,
    user_agent: str | None = None,
) -> tuple[UserSession, str]:
    if not verify_password(user.password_hash, current_password):
        raise UnauthorizedError("Your current password is incorrect.")
    validate_password_strength(new_password)
    if verify_password(user.password_hash, new_password):
        raise ValidationAppError("Please choose a new password different from your current one.")

    user.password_hash = hash_password(new_password)
    # Revoke ALL existing sessions (including the current one) and issue a rotated session.
    now = _utc_now()
    db.execute(
        update(UserSession)
        .where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    return create_user_session(db, user, settings, user_agent=user_agent)


def provision_admin_account(
    db: Session,
    *,
    full_name: str,
    email: str,
    password: str,
) -> tuple[User, bool]:
    """Idempotently ensure the initial ADMIN account exists without overwriting existing passwords."""
    clean_name = full_name.strip() or "LearnLens Administrator"
    clean_email = _validate_email(email)
    existing = db.scalar(select(User).where(User.email == clean_email))
    if existing:
        return existing, False

    validate_password_strength(password)
    admin = User(
        full_name=clean_name,
        email=clean_email,
        password_hash=hash_password(password),
        role=ROLE_ADMIN,
        is_active=True,
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)
    return admin, True


def list_users(db: Session) -> list[User]:
    return list(db.scalars(select(User).order_by(User.created_at.desc())).all())


def set_user_active_status(
    db: Session,
    *,
    target_user_id: str,
    is_active: bool,
    acting_admin: User,
) -> User:
    target = db.get(User, target_user_id)
    if not target:
        raise NotFoundError("We could not find that user account.")
    if target.id == acting_admin.id and not is_active:
        raise ValidationAppError("You cannot deactivate your own administrator account.")
    target.is_active = is_active
    db.commit()
    if not is_active:
        revoke_all_user_sessions(db, target.id)
    db.refresh(target)
    return target


def get_unowned_summary(db: Session) -> dict[str, int]:
    unowned_class_ids = list(
        db.scalars(select(Classroom.id).where(Classroom.owner_user_id.is_(None))).all()
    )
    if not unowned_class_ids:
        return {
            "unowned_classes": 0,
            "students_in_unowned_classes": 0,
            "assessments_in_unowned_classes": 0,
        }
    students_cnt = int(
        db.scalar(
            select(func.count(Student.id)).where(Student.class_id.in_(unowned_class_ids))
        )
        or 0
    )
    assessments_cnt = int(
        db.scalar(
            select(func.count(Assessment.id)).where(Assessment.class_id.in_(unowned_class_ids))
        )
        or 0
    )
    return {
        "unowned_classes": len(unowned_class_ids),
        "students_in_unowned_classes": students_cnt,
        "assessments_in_unowned_classes": assessments_cnt,
    }


def assign_unowned_classes(
    db: Session,
    *,
    target_user_id: str,
    class_ids: list[str] | None = None,
) -> tuple[int, User]:
    target = db.get(User, target_user_id)
    if not target:
        raise NotFoundError("Target user account was not found.")
    if not target.is_active:
        raise ValidationAppError("Cannot assign records to an inactive account.")

    stmt = (
        update(Classroom)
        .where(Classroom.owner_user_id.is_(None))
        .values(owner_user_id=target.id)
    )
    if class_ids:
        stmt = stmt.where(Classroom.id.in_(class_ids))
    res = db.execute(stmt)
    db.commit()
    return int(res.rowcount or 0), target
