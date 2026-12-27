"""Database service for classroom CRUD operations."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.models.classroom import Classroom
from app.models.student import Student
from app.schemas.classroom import ClassroomCreate, ClassroomResponse, ClassroomUpdate


def _to_response(cls: Classroom, student_count: int) -> ClassroomResponse:
    return ClassroomResponse(
        id=cls.id,
        name=cls.display_name,
        grade=cls.grade,
        subject=cls.subject,
        section=cls.section,
        academic_year=cls.academic_year,
        optional_label=cls.optional_label,
        student_count=student_count,
        created_at=cls.created_at,
        updated_at=cls.updated_at,
    )


def list_classes(
    db: Session,
    *,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[ClassroomResponse], int]:
    """List classes with optional search filter, pagination, and student counts."""
    filters = []
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Classroom.grade.ilike(pattern),
                Classroom.subject.ilike(pattern),
                Classroom.section.ilike(pattern),
                Classroom.optional_label.ilike(pattern),
            )
        )

    total_stmt = select(func.count(Classroom.id))
    if filters:
        total_stmt = total_stmt.where(*filters)
    total = int(db.scalar(total_stmt) or 0)

    count_subquery = (
        select(Student.class_id, func.count(Student.id).label("cnt"))
        .group_by(Student.class_id)
        .subquery()
    )

    stmt = (
        select(Classroom, func.coalesce(count_subquery.c.cnt, 0))
        .outerjoin(count_subquery, Classroom.id == count_subquery.c.class_id)
        .order_by(Classroom.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    if filters:
        stmt = stmt.where(*filters)

    rows = db.execute(stmt).all()
    items = [_to_response(cls, int(cnt)) for cls, cnt in rows]
    return items, total


def get_classroom_or_raise(db: Session, class_id: str) -> Classroom:
    """Return a Classroom model or raise a friendly NotFoundError."""
    classroom = db.get(Classroom, class_id)
    if not classroom:
        raise NotFoundError("We could not find that class. It may have been removed.")
    return classroom


def get_class_response(db: Session, class_id: str) -> ClassroomResponse:
    """Return a ClassroomResponse with live student count."""
    classroom = get_classroom_or_raise(db, class_id)
    student_count = int(
        db.scalar(select(func.count(Student.id)).where(Student.class_id == class_id)) or 0
    )
    return _to_response(classroom, student_count)


def create_class(db: Session, payload: ClassroomCreate) -> ClassroomResponse:
    """Create and persist a new classroom."""
    classroom = Classroom(
        grade=payload.grade,
        subject=payload.subject,
        section=payload.section,
        academic_year=payload.academic_year,
        optional_label=payload.optional_label,
    )
    db.add(classroom)
    db.commit()
    db.refresh(classroom)
    return _to_response(classroom, 0)


def update_class(
    db: Session, class_id: str, payload: ClassroomUpdate
) -> ClassroomResponse:
    """Apply partial updates to an existing classroom."""
    classroom = get_classroom_or_raise(db, class_id)
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(classroom, field, value)

    db.commit()
    db.refresh(classroom)
    student_count = int(
        db.scalar(select(func.count(Student.id)).where(Student.class_id == class_id)) or 0
    )
    return _to_response(classroom, student_count)


def delete_class(db: Session, class_id: str) -> None:
    """Delete a classroom and cascade-remove its students and assessment drafts."""
    classroom = get_classroom_or_raise(db, class_id)
    db.delete(classroom)
    db.commit()