"""REST endpoints for teacher registration, login, logout, session profile, and password change."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import (
    clear_auth_cookies,
    extract_client_ip,
    get_current_session,
    get_current_user,
    set_auth_cookies,
)
from app.db.session import get_db
from app.models.user import User, UserSession
from app.schemas.auth import (
    AuthSessionResponse,
    ChangePasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Create a new TEACHER account and start an HttpOnly cookie session."""
    user = auth_service.register_teacher(
        db,
        full_name=payload.full_name,
        email=payload.email,
        password=payload.password,
    )
    session_row, raw_token = auth_service.create_user_session(
        db,
        user,
        settings,
        user_agent=request.headers.get("user-agent"),
    )
    set_auth_cookies(
        response,
        request,
        settings,
        raw_session_token=raw_token,
        csrf_token=session_row.csrf_token,
    )
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session_row.csrf_token,
        expires_at=session_row.expires_at,
    )


@router.post("/login", response_model=AuthSessionResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Verify credentials and issue a freshly rotated HttpOnly cookie session."""
    ip = extract_client_ip(request)
    user = auth_service.authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        ip_address=ip,
        settings=settings,
    )
    # Invalidate any pre-existing session cookie (session fixation protection).
    previous_token = request.cookies.get(settings.session_cookie_name)
    if previous_token:
        auth_service.revoke_session(db, previous_token)

    session_row, raw_token = auth_service.create_user_session(
        db,
        user,
        settings,
        user_agent=request.headers.get("user-agent"),
    )
    set_auth_cookies(
        response,
        request,
        settings,
        raw_session_token=raw_token,
        csrf_token=session_row.csrf_token,
    )
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session_row.csrf_token,
        expires_at=session_row.expires_at,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> Response:
    """Revoke the current server-side session and clear auth cookies."""
    raw_token = request.cookies.get(settings.session_cookie_name)
    auth_service.revoke_session(db, raw_token)
    clear_auth_cookies(response, request, settings)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=AuthSessionResponse)
def get_me(
    session_row: UserSession = Depends(get_current_session),
) -> AuthSessionResponse:
    """Return the currently authenticated user profile and CSRF token."""
    return AuthSessionResponse(
        user=UserResponse.model_validate(session_row.user),
        csrf_token=session_row.csrf_token,
        expires_at=session_row.expires_at,
    )


@router.patch("/me", response_model=UserResponse)
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    updated = auth_service.update_profile(db, current_user, full_name=payload.full_name)
    return UserResponse.model_validate(updated)


@router.post("/change-password", response_model=AuthSessionResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    session_row: UserSession = Depends(get_current_session),
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    new_session, raw_token = auth_service.change_password(
        db,
        session_row.user,
        session_row,
        current_password=payload.current_password,
        new_password=payload.new_password,
        settings=settings,
        user_agent=request.headers.get("user-agent"),
    )
    set_auth_cookies(
        response,
        request,
        settings,
        raw_session_token=raw_token,
        csrf_token=new_session.csrf_token,
    )
    return AuthSessionResponse(
        user=UserResponse.model_validate(session_row.user),
        csrf_token=new_session.csrf_token,
        expires_at=new_session.expires_at,
    )
