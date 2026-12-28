"""Safe, idempotent import service for legacy localStorage workspace data."""

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.assessment import Assessment
from app.models.classroom import Classroom
from app.models.student import Student
from app.models.user import ROLE_ADMIN, User
from app.schemas.workspace import WorkspaceImportRequest, WorkspaceImportResponse


def _parse_iso_datetime(value: str | None) -> datetime:
    if not value:
        return datetime.now(timezone.utc)
    try:
        cleaned = value.strip()
        if cleaned.endswith("Z"):
            cleaned = f"{cleaned[:-1]}+00:00"
        parsed = datetime.fromisoformat(cleaned)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=timezone.utc)
        return parsed
    except ValueError:
        return datetime.now(timezone.utc)


def _normalize_id(raw_id: str | None, prefix: str) -> str:
    if raw_id and raw_id.strip():
        return raw_id.strip()[:64]
    return f"{prefix}-{uuid4()}"


def import_workspace(
    db: Session, payload: WorkspaceImportRequest, *, current_user: User | None = None
) -> WorkspaceImportResponse:
    """Import classes, students, and assessments idempotently in a single transaction."""
    summary = WorkspaceImportResponse()
    class_id_map: dict[str, str] = {}

    try:
        # 1. Classes — match by ID first, then by exact (grade, subject, section, academic_year)
        for legacy_cls in payload.classes:
            raw_id = (legacy_cls.id or "").strip()
            academic_year = (legacy_cls.academic_year or legacy_cls.academicYear or "").strip()
            if not academic_year:
                summary.warnings.append(
                    f'Skipped class "{legacy_cls.name or legacy_cls.grade}" because academic year was missing.'
                )
                summary.classes_skipped += 1
                continue

            existing: Classroom | None = db.get(Classroom, raw_id) if raw_id else None
            if existing and current_user is not None and current_user.role != ROLE_ADMIN and existing.owner_user_id != current_user.id:
                existing = None
            if not existing:
                q = select(Classroom).where(
                    func.lower(Classroom.grade) == legacy_cls.grade.strip().lower(),
                    func.lower(Classroom.subject) == legacy_cls.subject.strip().lower(),
                    func.lower(Classroom.section) == legacy_cls.section.strip().lower(),
                    func.lower(Classroom.academic_year) == academic_year.lower(),
                )
                if current_user is not None and current_user.role != ROLE_ADMIN:
                    q = q.where(Classroom.owner_user_id == current_user.id)
                existing = db.scalar(q)

            if existing:
                if raw_id:
                    class_id_map[raw_id] = existing.id
                summary.classes_skipped += 1
                continue

            label = (legacy_cls.optional_label or legacy_cls.name or "").strip() or None
            created_at = _parse_iso_datetime(legacy_cls.created_at or legacy_cls.createdAt)
            new_id = _normalize_id(raw_id, "cls")

            classroom = Classroom(
                id=new_id,
                owner_user_id=current_user.id if current_user is not None else None,
                grade=legacy_cls.grade.strip(),
                subject=legacy_cls.subject.strip(),
                section=legacy_cls.section.strip(),
                academic_year=academic_year,
                optional_label=label,
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(classroom)
            db.flush()
            if raw_id:
                class_id_map[raw_id] = classroom.id
            summary.classes_imported += 1

        # 2. Students — match by ID first, then by (class_id, lower(roll_number))
        for legacy_stu in payload.students:
            raw_stu_id = (legacy_stu.id or "").strip()
            raw_class_id = (legacy_stu.class_id or legacy_stu.classId or "").strip()
            target_class_id = class_id_map.get(raw_class_id, raw_class_id)
            roll = (legacy_stu.roll_number or legacy_stu.rollNumber or "").strip()
            name = (legacy_stu.name or legacy_stu.fullName or "").strip()

            tgt_cls = db.get(Classroom, target_class_id) if target_class_id else None
            if not tgt_cls or (current_user is not None and current_user.role != ROLE_ADMIN and tgt_cls.owner_user_id != current_user.id):
                summary.warnings.append(
                    f'Skipped student with roll "{roll or "?"}" because their class could not be found.'
                )
                summary.students_skipped += 1
                continue

            if not roll or not name:
                summary.warnings.append(
                    "Skipped a student record missing a roll number or name."
                )
                summary.students_skipped += 1
                continue

            existing_student = db.get(Student, raw_stu_id) if raw_stu_id else None
            if not existing_student:
                existing_student = db.scalar(
                    select(Student).where(
                        Student.class_id == target_class_id,
                        func.lower(Student.roll_number) == roll.lower(),
                    )
                )

            if existing_student:
                summary.students_skipped += 1
                continue

            created_at = _parse_iso_datetime(legacy_stu.created_at or legacy_stu.createdAt)
            student = Student(
                id=_normalize_id(raw_stu_id, "stu"),
                class_id=target_class_id,
                name=name,
                roll_number=roll,
                notes=legacy_stu.notes.strip() if legacy_stu.notes and legacy_stu.notes.strip() else None,
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(student)
            db.flush()
            summary.students_imported += 1

        # 3. Assessments — match by ID first, then by (class_id, lower(title), lower(subject))
        for legacy_asm in payload.assessments:
            raw_asm_id = (legacy_asm.id or "").strip()
            raw_class_id = (legacy_asm.class_id or legacy_asm.classId or "").strip()
            target_class_id = class_id_map.get(raw_class_id, raw_class_id)
            title = legacy_asm.title.strip()
            subject = legacy_asm.subject.strip()

            tgt_cls = db.get(Classroom, target_class_id) if target_class_id else None
            if not tgt_cls or (current_user is not None and current_user.role != ROLE_ADMIN and tgt_cls.owner_user_id != current_user.id):
                summary.warnings.append(
                    f'Skipped assessment "{title}" because its class could not be found.'
                )
                summary.assessments_skipped += 1
                continue

            existing_asm = db.get(Assessment, raw_asm_id) if raw_asm_id else None
            if not existing_asm:
                existing_asm = db.scalar(
                    select(Assessment).where(
                        Assessment.class_id == target_class_id,
                        func.lower(Assessment.title) == title.lower(),
                        func.lower(Assessment.subject) == subject.lower(),
                    )
                )

            if existing_asm:
                summary.assessments_skipped += 1
                continue

            raw_skills = legacy_asm.selected_skills or legacy_asm.skills or []
            skills = [s.strip() for s in raw_skills if s and s.strip()]
            q_count = int(legacy_asm.question_count or legacy_asm.questionCount or 10)
            q_count = max(5, min(30, q_count))

            raw_allocs = legacy_asm.skill_allocations or legacy_asm.skillAllocations or []
            allocations = [
                {
                    "skill": alloc.skill.strip(),
                    "question_count": int(
                        alloc.question_count
                        if alloc.question_count is not None
                        else (alloc.questionCount or 0)
                    ),
                }
                for alloc in raw_allocs
                if alloc.skill and alloc.skill.strip()
            ]
            if not allocations and skills:
                base = q_count // len(skills)
                rem = q_count % len(skills)
                allocations = [
                    {"skill": skill, "question_count": base + (1 if idx < rem else 0)}
                    for idx, skill in enumerate(skills)
                ]

            created_at = _parse_iso_datetime(legacy_asm.created_at or legacy_asm.createdAt)
            updated_at = _parse_iso_datetime(
                legacy_asm.updated_at or legacy_asm.updatedAt or legacy_asm.created_at or legacy_asm.createdAt
            )

            assessment = Assessment(
                id=_normalize_id(raw_asm_id, "asm"),
                class_id=target_class_id,
                title=title,
                subject=subject,
                selected_skills=skills,
                difficulty=legacy_asm.difficulty or "balanced",
                question_count=q_count,
                format=legacy_asm.format or "multiple_choice",
                instructions=(
                    legacy_asm.instructions.strip()
                    if legacy_asm.instructions and legacy_asm.instructions.strip()
                    else None
                ),
                skill_allocations=allocations,
                status=legacy_asm.status or "draft_blueprint",
                created_at=created_at,
                updated_at=updated_at,
            )
            db.add(assessment)
            db.flush()
            summary.assessments_imported += 1

        db.commit()
    except Exception:
        db.rollback()
        raise

    return summary