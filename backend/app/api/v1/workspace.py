"""REST endpoint for safe, idempotent localStorage workspace migration."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.workspace import WorkspaceImportRequest, WorkspaceImportResponse
from app.services import migration_service

router = APIRouter(prefix="/workspace", tags=["Workspace Migration"])


@router.post(
    "/import",
    response_model=WorkspaceImportResponse,
    status_code=status.HTTP_200_OK,
    summary="Import browser workspace data idempotently",
)
def import_workspace(
    payload: WorkspaceImportRequest,
    db: Session = Depends(get_db),
) -> WorkspaceImportResponse:
    return migration_service.import_workspace(db, payload)