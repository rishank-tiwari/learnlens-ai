"""REST endpoints for student roster management and bulk CSV import (authenticated & ownership-scoped)."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.common import PaginatedResponse
from app.schemas.student import (
    BulkStudentImportRequest,
    BulkStudentImportResponse,
    StudentCreate,
    StudentResponse,
    StudentUpdate,
)
from app.services import student_service

router = APIRouter(tags=["Students"])


@router.get(
    "/classes/{class_id}/students",
    response_model=PaginatedResponse[StudentResponse],
)
def list_class_students(
    class_id: str,
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=200, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PaginatedResponse[StudentResponse]:
    items, total = student_service.list_students(
        db, class_id, current_user=current_user, search=search, limit=limit, offset=offset
    )
    return PaginatedResponse(
        items=[StudentResponse.model_validate(item) for item in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/classes/{class_id}/students",
    response_model=StudentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_student(
    class_id: str,
    payload: StudentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentResponse:
    student = student_service.create_student(db, class_id, payload, current_user=current_user)
    return StudentResponse.model_validate(student)


@router.post(
    "/classes/{class_id}/students/bulk",
    response_model=BulkStudentImportResponse,
    status_code=status.HTTP_201_CREATED,
)
def bulk_import_students(
    class_id: str,
    payload: BulkStudentImportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> BulkStudentImportResponse:
    created = student_service.bulk_import_students(
        db, class_id, payload, current_user=current_user
    )
    return BulkStudentImportResponse(
        imported_count=len(created),
        items=[StudentResponse.model_validate(item) for item in created],
    )


@router.get("/students/{student_id}", response_model=StudentResponse)
def get_student(
    student_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentResponse:
    student = student_service.get_student_or_raise(db, student_id, current_user=current_user)
    return StudentResponse.model_validate(student)


@router.patch("/students/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: str,
    payload: StudentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentResponse:
    student = student_service.update_student(
        db, student_id, payload, current_user=current_user
    )
    return StudentResponse.model_validate(student)


@router.delete("/students/{student_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_student(
    student_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    student_service.delete_student(db, student_id, current_user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
