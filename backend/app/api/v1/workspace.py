"""REST endpoint for safe, idempotent localStorage workspace migration (authenticated)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.workspace import WorkspaceImportRequest, WorkspaceImportResponse
from app.services import migration_service

router = APIRouter(prefix="/workspace", tags=["Workspace Migration"])


@router.post(
    "/import",
    response_model=WorkspaceImportResponse,
    status_code=status.HTTP_200_OK,
    summary="Import browser workspace data idempotently into the signed-in teacher account",
)
def import_workspace(
    payload: WorkspaceImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WorkspaceImportResponse:
    return migration_service.import_workspace(db, payload, current_user=current_user)
