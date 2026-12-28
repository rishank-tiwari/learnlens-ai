"""Database service for assessment draft CRUD operations."""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.classroom import Classroom
from app.models.user import ROLE_ADMIN, User
from app.models.worksheet_issuance import WorksheetIssuance
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentResponse,
    AssessmentUpdate,
    SkillAllocationSchema,
)
from app.services.classroom_service import assert_classroom_access, get_classroom_or_raise
from app.services.curriculum_verification_service import validate_assessment_curriculum_alignment


def _build_default_allocations(skills: list[str], total: int) -> list[dict[str, object]]:
    if not skills or total <= 0:
        return []
    base = total // len(skills)
    remainder = total % len(skills)
    return [
        {"skill": skill, "question_count": base + (1 if idx < remainder else 0)}
        for idx, skill in enumerate(skills)
    ]


def _to_response(
    assessment: Assessment,
    classroom: Classroom,
    *,
    generated_question_count: int = 0,
    issued_worksheet_count: int = 0,
) -> AssessmentResponse:
    allocations = [
        SkillAllocationSchema(
            skill=str(entry.get("skill", "")),
            question_count=int(entry.get("question_count", entry.get("questionCount", 0))),
        )
        for entry in (assessment.skill_allocations or [])
    ]
    return AssessmentResponse(
        id=assessment.id,
        class_id=assessment.class_id,
        class_name=classroom.display_name,
        grade=classroom.grade,
        title=assessment.title,
        subject=assessment.subject,
        topic=assessment.topic,
        selected_skills=list(assessment.selected_skills or []),
        difficulty=assessment.difficulty,
        question_count=assessment.question_count,
        format=assessment.format,
        instructions=assessment.instructions,
        skill_allocations=allocations,
        status=assessment.status,
        board_id=assessment.board_id,
        curriculum_version_id=assessment.curriculum_version_id,
        grade_id=assessment.grade_id,
        stream_id=assessment.stream_id,
        subject_id=assessment.subject_id,
        chapter_id=assessment.chapter_id,
        topic_id=assessment.topic_id,
        question_types=list(assessment.question_types or ["mcq_single"]),
        bloom_distribution=dict(assessment.bloom_distribution or {}),
        generation_seed=assessment.generation_seed,
        generated_question_count=generated_question_count,
        issued_worksheet_count=issued_worksheet_count,
        created_at=assessment.created_at,
        updated_at=assessment.updated_at,
    )


def _load_counts(db: Session, assessment_ids: list[str]) -> tuple[dict[str, int], dict[str, int]]:
    if not assessment_ids:
        return {}, {}
    q_rows = db.execute(
        select(AssessmentQuestion.assessment_id, func.count(AssessmentQuestion.id))
        .where(AssessmentQuestion.assessment_id.in_(assessment_ids))
        .group_by(AssessmentQuestion.assessment_id)
    ).all()
    w_rows = db.execute(
        select(WorksheetIssuance.assessment_id, func.count(WorksheetIssuance.id))
        .where(WorksheetIssuance.assessment_id.in_(assessment_ids))
        .group_by(WorksheetIssuance.assessment_id)
    ).all()
    return (
        {str(aid): int(cnt) for aid, cnt in q_rows},
        {str(aid): int(cnt) for aid, cnt in w_rows},
    )


def list_assessments(
    db: Session,
    *,
    current_user: User | None = None,
    class_id: str | None = None,
    status: str | None = None,
    search: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AssessmentResponse], int]:
    filters = []
    if current_user is not None and current_user.role != ROLE_ADMIN:
        filters.append(Classroom.owner_user_id == current_user.id)
    if class_id and class_id.strip():
        filters.append(Assessment.class_id == class_id.strip())
    if status and status.strip():
        filters.append(Assessment.status == status.strip())
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                Assessment.title.ilike(pattern),
                Assessment.subject.ilike(pattern),
                Assessment.topic.ilike(pattern),
                Classroom.optional_label.ilike(pattern),
                Classroom.grade.ilike(pattern),
            )
        )

    total_stmt = select(func.count(Assessment.id)).join(
        Classroom, Assessment.class_id == Classroom.id
    )
    if filters:
        total_stmt = total_stmt.where(*filters)
    total = int(db.scalar(total_stmt) or 0)

    stmt = (
        select(Assessment)
        .join(Classroom, Assessment.class_id == Classroom.id)
        .options(joinedload(Assessment.classroom))
        .order_by(Assessment.created_at.desc())
        .offset(offset)
        .limit(limit)
    )
    if filters:
        stmt = stmt.where(*filters)

    rows = db.scalars(stmt).unique().all()
    q_counts, w_counts = _load_counts(db, [row.id for row in rows])
    return [
        _to_response(
            row,
            row.classroom,
            generated_question_count=q_counts.get(row.id, 0),
            issued_worksheet_count=w_counts.get(row.id, 0),
        )
        for row in rows
    ], total


def get_assessment_or_raise(
    db: Session, assessment_id: str, *, current_user: User | None = None
) -> Assessment:
    assessment = db.scalar(
        select(Assessment)
        .options(joinedload(Assessment.classroom))
        .where(Assessment.id == assessment_id)
    )
    if not assessment:
        raise NotFoundError("We could not find that assessment. It may have been deleted.")
    assert_classroom_access(assessment.classroom, current_user)
    return assessment


def get_assessment_response(db: Session, assessment_id: str, *, current_user: User | None = None) -> AssessmentResponse:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    q_counts, w_counts = _load_counts(db, [assessment.id])
    return _to_response(
        assessment,
        assessment.classroom,
        generated_question_count=q_counts.get(assessment.id, 0),
        issued_worksheet_count=w_counts.get(assessment.id, 0),
    )


def create_assessment(db: Session, payload: AssessmentCreate, *, current_user: User | None = None) -> AssessmentResponse:
    classroom = get_classroom_or_raise(db, payload.class_id, current_user=current_user)
    validate_assessment_curriculum_alignment(
        db,
        board_id=payload.board_id,
        curriculum_version_id=payload.curriculum_version_id,
        grade_id=payload.grade_id,
        stream_id=payload.stream_id,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        topic_id=payload.topic_id,
    )
    allocations = (
        [item.model_dump() for item in payload.skill_allocations]
        if payload.skill_allocations
        else _build_default_allocations(payload.selected_skills, payload.question_count)
    )
    assessment = Assessment(
        class_id=classroom.id,
        title=payload.title,
        subject=payload.subject,
        topic=payload.topic,
        selected_skills=payload.selected_skills,
        difficulty=payload.difficulty,
        question_count=payload.question_count,
        format=payload.format,
        instructions=payload.instructions.strip() if payload.instructions else None,
        skill_allocations=allocations,
        status=payload.status,
        board_id=payload.board_id,
        curriculum_version_id=payload.curriculum_version_id,
        grade_id=payload.grade_id,
        stream_id=payload.stream_id,
        subject_id=payload.subject_id,
        chapter_id=payload.chapter_id,
        topic_id=payload.topic_id,
        question_types=list(payload.question_types or ["mcq_single"]),
        bloom_distribution=dict(payload.bloom_distribution or {}),
        generation_seed=payload.generation_seed,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return _to_response(assessment, classroom)


def update_assessment(
    db: Session, assessment_id: str, payload: AssessmentUpdate, *, current_user: User | None = None
) -> AssessmentResponse:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    updates = payload.model_dump(exclude_unset=True)

    if "title" in updates and updates["title"] is not None:
        updates["title"] = updates["title"].strip()
    if "subject" in updates and updates["subject"] is not None:
        updates["subject"] = updates["subject"].strip()
    if "topic" in updates:
        raw_topic = updates["topic"]
        updates["topic"] = raw_topic.strip() if raw_topic and raw_topic.strip() else None
    if "instructions" in updates:
        raw_inst = updates["instructions"]
        updates["instructions"] = raw_inst.strip() if raw_inst and raw_inst.strip() else None
    if "skill_allocations" in updates and updates["skill_allocations"] is not None:
        updates["skill_allocations"] = [
            item.model_dump() if hasattr(item, "model_dump") else item
            for item in updates["skill_allocations"]
        ]

    for field, value in updates.items():
        setattr(assessment, field, value)
    if any(k in updates for k in ("board_id", "curriculum_version_id", "grade_id", "stream_id", "subject_id", "chapter_id", "topic_id")):
        validate_assessment_curriculum_alignment(
            db,
            board_id=assessment.board_id,
            curriculum_version_id=assessment.curriculum_version_id,
            grade_id=assessment.grade_id,
            stream_id=assessment.stream_id,
            subject_id=assessment.subject_id,
            chapter_id=assessment.chapter_id,
            topic_id=assessment.topic_id,
        )

    if ("selected_skills" in updates or "question_count" in updates) and "skill_allocations" not in updates:
        assessment.skill_allocations = _build_default_allocations(
            assessment.selected_skills, assessment.question_count
        )

    db.commit()
    db.refresh(assessment)
    q_counts, w_counts = _load_counts(db, [assessment.id])
    return _to_response(
        assessment,
        assessment.classroom,
        generated_question_count=q_counts.get(assessment.id, 0),
        issued_worksheet_count=w_counts.get(assessment.id, 0),
    )


def delete_assessment(db: Session, assessment_id: str, *, current_user: User | None = None) -> None:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    db.delete(assessment)
    db.commit()
