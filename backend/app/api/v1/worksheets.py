"""REST endpoints for validating opaque worksheet QR tokens."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import worksheet_service

router = APIRouter(prefix="/worksheets", tags=["Worksheets"])


@router.get("/verify-qr/{qr_token}")
def verify_worksheet_qr_token(
    qr_token: str,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Validate an opaque QR token issued for a printed student worksheet."""
    return worksheet_service.verify_qr_token(db, qr_token)
