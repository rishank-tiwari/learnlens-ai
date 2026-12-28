"""Database service for student CRUD and atomic bulk CSV import."""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.student import Student
from app.models.user import User
from app.schemas.student import (
    BulkStudentImportRequest,
    StudentCreate,
    StudentUpdate,
)
from app.services.classroom_service import assert_classroom_access, get_classroom_or_raise


def _ensure_unique_roll(
    db: Session,
    class_id: str,
    roll_number: str,
    *,
    exclude_student_id: str | None = None,
) -> None:
    stmt = select(Student.id).where(
        Student.class_id == class_id,
        func.lower(Student.roll_number) == roll_number.strip().lower(),
    )
    if exclude_student_id:
        stmt = stmt.where(Student.id != exclude_student_id)
    if db.scalar(stmt) is not None:
        raise ConflictError(
            "This roll number is already used in this class. Please choose another."
        )


def list_students(
    db: Session,
    class_id: str,
    *,
    current_user: User | None = None,
    search: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[Student], int]:
    """List students belonging to an owned class."""
    get_classroom_or_raise(db, class_id, current_user=current_user)

    filters = [Student.class_id == class_id]
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Student.name.ilike(pattern),
                Student.roll_number.ilike(pattern),
                Student.notes.ilike(pattern),
            )
        )

    total = int(db.scalar(select(func.count(Student.id)).where(*filters)) or 0)
    items = list(
        db.scalars(
            select(Student)
            .where(*filters)
            .order_by(Student.roll_number.asc(), Student.name.asc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return items, total


def get_student_or_raise(
    db: Session, student_id: str, *, current_user: User | None = None
) -> Student:
    """Fetch a student by ID after enforcing owning classroom access."""
    student = db.get(Student, student_id)
    if not student:
        raise NotFoundError("We could not find that student record.")
    if current_user is not None:
        classroom = get_classroom_or_raise(db, student.class_id, current_user=current_user)
        assert_classroom_access(classroom, current_user)
    return student


def create_student(
    db: Session, class_id: str, payload: StudentCreate, *, current_user: User | None = None
) -> Student:
    """Add a student to an owned class with unique roll-number protection."""
    get_classroom_or_raise(db, class_id, current_user=current_user)
    _ensure_unique_roll(db, class_id, payload.roll_number)

    student = Student(
        class_id=class_id,
        name=payload.name,
        roll_number=payload.roll_number,
        notes=payload.notes,
    )
    db.add(student)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "This roll number is already used in this class. Please choose another."
        ) from exc
    db.refresh(student)
    return student


def update_student(
    db: Session, student_id: str, payload: StudentUpdate, *, current_user: User | None = None
) -> Student:
    """Update an owned student while preserving class roll uniqueness."""
    student = get_student_or_raise(db, student_id, current_user=current_user)
    updates = payload.model_dump(exclude_unset=True)

    if "roll_number" in updates and updates["roll_number"] is not None:
        _ensure_unique_roll(
            db,
            student.class_id,
            updates["roll_number"],
            exclude_student_id=student.id,
        )

    for field, value in updates.items():
        setattr(student, field, value)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "This roll number is already used in this class. Please choose another."
        ) from exc
    db.refresh(student)
    return student


def delete_student(
    db: Session, student_id: str, *, current_user: User | None = None
) -> None:
    """Delete an owned student record."""
    student = get_student_or_raise(db, student_id, current_user=current_user)
    db.delete(student)
    db.commit()


def bulk_import_students(
    db: Session, class_id: str, payload: BulkStudentImportRequest, *, current_user: User | None = None
) -> list[Student]:
    """Validate and insert a batch of students atomically into an owned class."""
    get_classroom_or_raise(db, class_id, current_user=current_user)

    existing_rolls = {
        roll.strip().lower()
        for roll in db.scalars(
            select(Student.roll_number).where(Student.class_id == class_id)
        ).all()
    }
    seen_in_batch: set[str] = set()
    row_errors: list[dict[str, object]] = []
    new_students: list[Student] = []

    for index, item in enumerate(payload.students, start=1):
        name = item.name.strip()
        roll = item.roll_number.strip()
        notes = item.notes.strip() if item.notes else None
        normalized_roll = roll.lower()

        if not roll:
            row_errors.append({"row": index, "message": "Roll number is missing."})
        elif len(name) < 2:
            row_errors.append(
                {"row": index, "message": "Student name must be at least 2 characters."}
            )
        elif normalized_roll in existing_rolls:
            row_errors.append(
                {
                    "row": index,
                    "message": f'Roll number "{roll}" is already used in this class.',
                }
            )
        elif normalized_roll in seen_in_batch:
            row_errors.append(
                {
                    "row": index,
                    "message": f'Roll number "{roll}" appears more than once in your upload.',
                }
            )
        else:
            seen_in_batch.add(normalized_roll)
            new_students.append(
                Student(
                    class_id=class_id,
                    name=name,
                    roll_number=roll,
                    notes=notes or None,
                )
            )

    if row_errors:
        first_msg = str(row_errors[0]["message"])
        raise ValidationAppError(
            message=f"Could not import students: {first_msg}",
            errors=row_errors,
        )

    db.add_all(new_students)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "One or more roll numbers already exist in this class. No students were added."
        ) from exc

    for student in new_students:
        db.refresh(student)
    return new_students