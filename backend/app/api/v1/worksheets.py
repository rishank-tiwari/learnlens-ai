"""REST endpoints for QR verification, OMR image scanning, manual review, and evaluation."""

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.omr import OmrConfirmRequest, OmrCorrectionsRequest, OmrScanResponse
from app.services import omr_service, worksheet_service
from app.services.omr.scanner import MAX_IMAGE_BYTES

router = APIRouter(prefix="/worksheets", tags=["Worksheets"])

_ALLOWED_MIME = frozenset({"image/jpeg", "image/jpg", "image/png", "image/webp", "application/octet-stream"})


@router.get("/verify-qr/{qr_token}")
def verify_worksheet_qr_token(
    qr_token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    """Validate an opaque QR token issued for an owned student worksheet."""
    return worksheet_service.verify_qr_token(db, qr_token, current_user=current_user)


@router.post("/scan-omr", response_model=OmrScanResponse, status_code=status.HTTP_201_CREATED)
async def scan_omr_worksheet(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OmrScanResponse:
    """Upload a completed OMR sheet photo, decode its QR token, align, detect bubbles, and evaluate."""
    ctype = (file.content_type or "").split(";", 1)[0].strip().lower()
    if ctype and ctype not in _ALLOWED_MIME:
        raise ValidationAppError(
            "Unsupported file type. Upload a JPG, PNG, or WEBP photograph of the OMR answer sheet."
        )
    raw = await file.read(MAX_IMAGE_BYTES + 1)
    if len(raw) > MAX_IMAGE_BYTES:
        raise ValidationAppError("Image is too large (max 4 MB per upload). Please use a smaller photo.")
    return omr_service.process_omr_upload(db, raw, current_user=current_user)


@router.get("/scans", response_model=list[OmrScanResponse])
def list_omr_scans(
    assessment_id: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OmrScanResponse]:
    """List OMR scans belonging to the current teacher's classrooms."""
    return omr_service.list_scans(db, current_user=current_user, assessment_id=assessment_id)


@router.get("/scans/{scan_id}", response_model=OmrScanResponse)
def get_omr_scan(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OmrScanResponse:
    """Retrieve one OMR scan with full detection scores and evaluation summary."""
    return omr_service.get_scan(db, scan_id, current_user=current_user)


@router.patch("/scans/{scan_id}/corrections", response_model=OmrScanResponse)
def update_omr_corrections(
    scan_id: str,
    payload: OmrCorrectionsRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OmrScanResponse:
    """Apply manual teacher corrections to detected MCQ answers and recompute score."""
    return omr_service.apply_manual_corrections(db, scan_id, payload, current_user=current_user)


@router.post("/scans/{scan_id}/confirm", response_model=OmrScanResponse)
def confirm_omr_scan(
    scan_id: str,
    payload: OmrConfirmRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OmrScanResponse:
    """Finalize an OMR evaluation after all uncertain items have been resolved."""
    return omr_service.confirm_scan_evaluation(
        db,
        scan_id,
        notes=(payload.notes if payload else None),
        current_user=current_user,
    )


@router.get("/scans/{scan_id}/report/pdf")
def download_omr_report_pdf(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Download the printable multilingual Evaluation Report PDF for a scanned sheet."""
    pdf_bytes, filename = omr_service.export_scan_report_pdf(db, scan_id, current_user=current_user)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.delete("/scans/{scan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_omr_scan(
    scan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Delete an OMR scan evaluation (owner or ADMIN only)."""
    omr_service.delete_scan(db, scan_id, current_user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
