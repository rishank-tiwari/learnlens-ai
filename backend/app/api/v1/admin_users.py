"""Admin-only endpoints for user status management and controlled ownership migration."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import require_admin_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    AdminUserStatusRequest,
    AssignUnownedRequest,
    AssignUnownedResponse,
    UnownedSummaryResponse,
    UserResponse,
)
from app.services import auth_service

router = APIRouter(prefix="/admin", tags=["Admin Users & Ownership"])


@router.get("/users", response_model=list[UserResponse])
def list_all_users(
    _admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> list[UserResponse]:
    users = auth_service.list_users(db)
    return [UserResponse.model_validate(u) for u in users]


@router.patch("/users/{user_id}/status", response_model=UserResponse)
def update_user_status(
    user_id: str,
    payload: AdminUserStatusRequest,
    acting_admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> UserResponse:
    updated = auth_service.set_user_active_status(
        db,
        target_user_id=user_id,
        is_active=payload.is_active,
        acting_admin=acting_admin,
    )
    return UserResponse.model_validate(updated)


@router.get("/ownership/unowned-summary", response_model=UnownedSummaryResponse)
def unowned_summary(
    _admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> UnownedSummaryResponse:
    return UnownedSummaryResponse(**auth_service.get_unowned_summary(db))


@router.post("/ownership/assign-unowned", response_model=AssignUnownedResponse)
def assign_unowned(
    payload: AssignUnownedRequest,
    _admin: User = Depends(require_admin_user),
    db: Session = Depends(get_db),
) -> AssignUnownedResponse:
    count, target = auth_service.assign_unowned_classes(
        db,
        target_user_id=payload.target_user_id,
        class_ids=payload.class_ids,
    )
    return AssignUnownedResponse(
        assigned_classes=count,
        target_user_id=target.id,
        target_user_email=target.email,
    )
