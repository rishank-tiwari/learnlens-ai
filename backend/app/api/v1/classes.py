"""REST endpoints for classroom CRUD (authenticated & ownership-scoped)."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.classroom import ClassroomCreate, ClassroomResponse, ClassroomUpdate
from app.schemas.common import PaginatedResponse
from app.services import classroom_service

router = APIRouter(prefix="/classes", tags=["Classes"])


@router.get("", response_model=PaginatedResponse[ClassroomResponse])
def list_classes(
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[ClassroomResponse]:
    items, total = classroom_service.list_classes(
        db, current_user=current_user, search=search, limit=limit, offset=offset
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "", response_model=ClassroomResponse, status_code=status.HTTP_201_CREATED
)
def create_class(
    payload: ClassroomCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomResponse:
    return classroom_service.create_class(db, payload, current_user=current_user)


@router.get("/{class_id}", response_model=ClassroomResponse)
def get_class(
    class_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomResponse:
    return classroom_service.get_class_response(db, class_id, current_user=current_user)


@router.patch("/{class_id}", response_model=ClassroomResponse)
def update_class(
    class_id: str,
    payload: ClassroomUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassroomResponse:
    return classroom_service.update_class(db, class_id, payload, current_user=current_user)


@router.delete("/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_class(
    class_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    classroom_service.delete_class(db, class_id, current_user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
