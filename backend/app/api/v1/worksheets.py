"""REST endpoints for validating opaque worksheet QR tokens (authenticated & ownership-scoped)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.services import worksheet_service

router = APIRouter(prefix="/worksheets", tags=["Worksheets"])


@router.get("/verify-qr/{qr_token}")
def verify_worksheet_qr_token(
    qr_token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Validate an opaque QR token issued for an owned student worksheet."""
    return worksheet_service.verify_qr_token(db, qr_token, current_user=current_user)
