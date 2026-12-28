"""Service orchestrating local multi-subject question generation, editing, validation, and approval."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
import random
import time
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.assessment import Assessment
from app.models.user import User
from app.models.assessment_question import AssessmentQuestion
from app.models.curriculum import (
    Board,
    Chapter,
    CurriculumVersion,
    Grade,
    Stream,
    Subject,
    Topic,
    VerifiedContent,
)
from app.models.generation import GenerationRun, QuestionHistory, QuestionSource
from app.schemas.question import (
    GenerateQuestionsRequest,
    GenerateQuestionsResponse,
    GenerationRunResponse,
    GenerationStatsSchema,
    QuestionResponse,
    QuestionUpdateRequest,
    ValidationReport,
)
from app.services.assessment_service import get_assessment_or_raise
from app.services.curriculum_verification_service import verify_assessment_curriculum_or_raise
from app.services.generator.base import (
    GeneratedItem,
    GenerationConfig,
    hash_prompt,
    normalize_prompt_text,
    parse_grade_number,
)
from app.services.generator.orchestrator import QuestionGenerationOrchestrator
from app.services.question_validator import validate_assessment_questions

logger = logging.getLogger(__name__)


def _resolve_engine_key(subject_name: str, subject_row: Subject | None) -> str:
    if subject_row and subject_row.engine_key:
        return subject_row.engine_key
    s = subject_name.lower()
    if "math" in s:
        return "mathematics"
    if any(k in s for k in ("phys", "chem", "bio", "science")):
        return "science"
    if "english" in s:
        return "english"
    if "hindi" in s or "हिंद" in subject_name or "हिन्द" in subject_name:
        return "hindi"
    if any(k in s for k in ("evs", "environment")):
        return "evs"
    if any(k in s for k in ("computer", "coding", "informatics")):
        return "computer_science"
    if any(k in s for k in ("social", "hist", "geo", "civ", "polit", "econ")):
        return "social_studies"
    return "general_knowledge"


def _build_generation_config(
    db: Session,
    assessment: Assessment,
    *,
    seed: int,
    allow_reuse: bool = False,
    question_types_override: list[str] | None = None,
    extra_avoid_prompts: list[str] | None = None,
) -> tuple[GenerationConfig, str]:
    board_row = db.get(Board, assessment.board_id) if assessment.board_id else None
    grade_row = db.get(Grade, assessment.grade_id) if assessment.grade_id else None
    stream_row = db.get(Stream, assessment.stream_id) if assessment.stream_id else None
    subject_row = db.get(Subject, assessment.subject_id) if assessment.subject_id else None
    chapter_row = db.get(Chapter, assessment.chapter_id) if assessment.chapter_id else None
    topic_row = db.get(Topic, assessment.topic_id) if assessment.topic_id else None

    grade_num = (
        grade_row.grade_number
        if grade_row
        else parse_grade_number(assessment.classroom.grade)
    )
    board_code = board_row.code if board_row else "CBSE"
    subject_code = subject_row.code if subject_row else assessment.subject.upper()[:16]
    engine_key = _resolve_engine_key(assessment.subject, subject_row)

    avoid_hashes: set[str] = set()
    if not allow_reuse:
        hist_rows = db.scalars(
            select(QuestionHistory.question_hash).where(
                QuestionHistory.board_code == board_code,
                QuestionHistory.grade_number == grade_num,
                QuestionHistory.subject_code == subject_code,
            )
        ).all()
        avoid_hashes.update(hist_rows)
    for txt in extra_avoid_prompts or []:
        avoid_hashes.add(hash_prompt(txt))

    vc_rows = list(
        db.scalars(
            select(VerifiedContent).where(
                VerifiedContent.subject_code == subject_code,
                VerifiedContent.min_grade <= grade_num,
                VerifiedContent.max_grade >= grade_num,
            )
        ).all()
    )
    verified_contents = [
        {
            "id": vc.id,
            "content": vc.content,
            "source_reference": vc.source_reference,
        }
        for vc in vc_rows
    ]

    q_types = list(
        question_types_override
        or assessment.question_types
        or ["mcq_single"]
    )
    config = GenerationConfig(
        subject=assessment.subject,
        subject_code=subject_code,
        engine_key=engine_key,
        grade_number=grade_num,
        board_code=board_code,
        academic_year=assessment.classroom.academic_year or "2026-2027",
        stream_code=stream_row.code if stream_row else None,
        chapter_name=chapter_row.name if chapter_row else None,
        topic_name=topic_row.name if topic_row else assessment.topic,
        skills=list(assessment.selected_skills or []),
        skill_allocations=list(assessment.skill_allocations or []),
        difficulty=assessment.difficulty,
        question_count=assessment.question_count,
        question_types=q_types,
        bloom_distribution=dict(assessment.bloom_distribution or {}),
        seed=seed,
        allow_reuse=allow_reuse,
        avoid_hashes=avoid_hashes,
        verified_contents=verified_contents,
    )
    return config, board_code


def _to_orm_question(assessment_id: str, order: int, item: GeneratedItem) -> AssessmentQuestion:
    return AssessmentQuestion(
        assessment_id=assessment_id,
        question_order=order,
        question_type=item.question_type,
        question_text=item.question_text.strip(),
        options=dict(item.options),
        correct_option=item.correct_option,
        explanation=item.explanation.strip(),
        skill=item.skill.strip(),
        difficulty=item.difficulty,
        cognitive_level=item.cognitive_level,
        misconception_mappings=dict(item.misconception_mappings),
        answer_data=dict(item.answer_data or {}),
        provenance=dict(item.provenance or {}),
    )


def list_questions(db: Session, assessment_id: str, *, current_user: User | None = None) -> list[AssessmentQuestion]:
    get_assessment_or_raise(db, assessment_id, current_user=current_user)
    return list(
        db.scalars(
            select(AssessmentQuestion)
            .where(AssessmentQuestion.assessment_id == assessment_id)
            .order_by(AssessmentQuestion.question_order.asc())
        ).all()
    )


def list_generation_history(db: Session, assessment_id: str, *, current_user: User | None = None) -> list[GenerationRunResponse]:
    get_assessment_or_raise(db, assessment_id, current_user=current_user)
    runs = list(
        db.scalars(
            select(GenerationRun)
            .where(GenerationRun.assessment_id == assessment_id)
            .order_by(GenerationRun.created_at.desc())
            .limit(50)
        ).all()
    )
    return [GenerationRunResponse.model_validate(r) for r in runs]


def get_question_or_raise(
    db: Session, assessment_id: str, question_id: str
) -> AssessmentQuestion:
    question = db.scalar(
        select(AssessmentQuestion).where(
            AssessmentQuestion.id == question_id,
            AssessmentQuestion.assessment_id == assessment_id,
        )
    )
    if not question:
        raise NotFoundError("We could not find that question in this assessment.")
    return question


def generate_questions_for_assessment(
    db: Session,
    assessment_id: str,
    settings: Settings,
    payload: GenerateQuestionsRequest,
    *,
    current_user: User | None = None,
) -> GenerateQuestionsResponse:
    cid = f"gen-{uuid4().hex[:10]}"
    t0 = time.monotonic()
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    alignment = verify_assessment_curriculum_or_raise(db, assessment)
    previous_status = assessment.status

    if payload.topic is not None:
        cleaned_topic = payload.topic.strip()
        assessment.topic = cleaned_topic or None
    if payload.question_types:
        assessment.question_types = [t.strip().lower() for t in payload.question_types if t.strip()]

    seed = (
        payload.seed
        if payload.seed is not None
        else (random.SystemRandom().randint(1, 2_000_000_000))
    )
    config, board_code = _build_generation_config(
        db,
        assessment,
        seed=seed,
        allow_reuse=payload.allow_reuse,
        question_types_override=payload.question_types,
    )

    orchestrator = QuestionGenerationOrchestrator(
        max_attempts_multiplier=settings.generator_max_attempts_multiplier
    )
    logger.info(
        "local_gen.started | cid=%s assessment_id=%s engine=%s board=%s grade=%d count=%d seed=%d",
        cid,
        assessment_id,
        config.engine_key,
        board_code,
        config.grade_number,
        config.question_count,
        seed,
    )

    try:
        items, stats = orchestrator.generate(config, strict_count=True)
    except Exception as exc:
        run = GenerationRun(
            assessment_id=assessment_id,
            curriculum_version_id=assessment.curriculum_version_id,
            generator_version=settings.generator_version,
            seed=seed,
            status="failed",
            requested_count=config.question_count,
            generated_count=0,
            rejected_count=0,
            stats={},
            error_message=str(exc),
            completed_at=datetime.now(timezone.utc),
        )
        assessment.status = previous_status
        db.add(run)
        db.commit()
        raise

    # Atomic replace inside single DB transaction so existing questions stay safe on failure.
    if payload.replace_existing:
        db.execute(
            delete(AssessmentQuestion).where(
                AssessmentQuestion.assessment_id == assessment_id
            )
        )
        db.flush()

    orm_rows: list[AssessmentQuestion] = []
    for idx, item in enumerate(items, start=1):
        is_syllabus_verified = bool(
            alignment.get("chapter_verification_status") == "VERIFIED"
            and alignment.get("topic_verification_status") == "VERIFIED"
            and len(alignment.get("verified_learning_outcome_codes") or []) > 0
        )
        item.provenance = {
            **(item.provenance or {}),
            "board_code": board_code,
            "academic_year": config.academic_year,
            "curriculum_version": alignment.get("chapter_curriculum_version") or (cv_row.version if (cv_row := (db.get(CurriculumVersion, assessment.curriculum_version_id) if assessment.curriculum_version_id else None)) else None),
            "grade_number": config.grade_number,
            "subject_code": config.subject_code,
            "chapter_name": config.chapter_name,
            "topic_name": config.topic_name,
            "syllabus_verified": is_syllabus_verified,
            "verified_source_document": alignment.get("topic_source_document") or alignment.get("chapter_source_document"),
            "page_references": alignment.get("topic_page_references") or alignment.get("chapter_page_references"),
            "chapter_verification_status": alignment.get("chapter_verification_status"),
            "topic_verification_status": alignment.get("topic_verification_status"),
            "verified_learning_outcome_codes": alignment.get("verified_learning_outcome_codes") or [],
        }
        row = _to_orm_question(assessment_id, idx, item)
        db.add(row)
        db.flush()
        orm_rows.append(row)
        db.add(
            QuestionSource(
                question_id=row.id,
                template_id=item.template_id,
                verified_content_id=item.verified_content_id,
                engine_key=item.engine_key,
                generation_method=item.generation_method,
                source_reference=item.source_reference,
            )
        )
        db.add(
            QuestionHistory(
                board_code=board_code,
                curriculum_version=config.academic_year,
                grade_number=config.grade_number,
                subject_code=config.subject_code,
                chapter_name=config.chapter_name,
                topic_name=config.topic_name,
                skill=item.skill,
                question_hash=hash_prompt(item.question_text),
                normalized_prompt=normalize_prompt_text(item.question_text),
                assessment_id=assessment_id,
            )
        )

    db.flush()
    report = validate_assessment_questions(assessment, orm_rows)
    assessment.generation_seed = seed
    assessment.status = "questions_ready" if (report.is_valid and not stats.exhausted) else "needs_review"

    run = GenerationRun(
        assessment_id=assessment_id,
        curriculum_version_id=assessment.curriculum_version_id,
        generator_version=settings.generator_version,
        seed=seed,
        status="partial" if stats.exhausted else "completed",
        requested_count=stats.requested_count,
        generated_count=stats.generated_count,
        rejected_count=stats.rejected_count,
        stats={
            "duplicates_skipped": stats.duplicates_skipped,
            "methods_used": stats.methods_used,
            "question_types_used": stats.question_types_used,
            "exhausted": stats.exhausted,
            "exhaustion_note": stats.exhaustion_note,
        },
        completed_at=datetime.now(timezone.utc),
    )
    db.add(run)
    db.commit()

    for row in orm_rows:
        db.refresh(row)

    elapsed_ms = int((time.monotonic() - t0) * 1000)
    logger.info(
        "local_gen.completed | cid=%s assessment_id=%s status=%s generated=%d elapsed_ms=%d",
        cid,
        assessment_id,
        assessment.status,
        len(orm_rows),
        elapsed_ms,
    )

    return GenerateQuestionsResponse(
        assessment_id=assessment_id,
        status=assessment.status,
        questions=[QuestionResponse.model_validate(row) for row in orm_rows],
        validation=report,
        generation_stats=GenerationStatsSchema(
            seed=stats.seed,
            requested_count=stats.requested_count,
            generated_count=stats.generated_count,
            rejected_count=stats.rejected_count,
            duplicates_skipped=stats.duplicates_skipped,
            methods_used=stats.methods_used,
            question_types_used=stats.question_types_used,
            exhausted=stats.exhausted,
            exhaustion_note=stats.exhaustion_note,
        ),
    )


def regenerate_single_question(
    db: Session,
    assessment_id: str,
    question_id: str,
    settings: Settings,
    *,
    current_user: User | None = None,
) -> tuple[AssessmentQuestion, ValidationReport]:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    target = get_question_or_raise(db, assessment_id, question_id)
    existing = list_questions(db, assessment_id)
    avoid_texts = [q.question_text for q in existing]

    seed = random.SystemRandom().randint(1, 2_000_000_000)
    config, board_code = _build_generation_config(
        db,
        assessment,
        seed=seed,
        allow_reuse=False,
        extra_avoid_prompts=avoid_texts,
    )
    orchestrator = QuestionGenerationOrchestrator(
        max_attempts_multiplier=settings.generator_max_attempts_multiplier
    )
    items, _ = orchestrator.generate(
        config,
        target_skill=target.skill,
        target_type=target.question_type,
        count_override=1,
        strict_count=True,
    )
    new_item = items[0]
    target.question_type = new_item.question_type
    target.question_text = new_item.question_text.strip()
    target.options = dict(new_item.options)
    target.correct_option = new_item.correct_option
    target.explanation = new_item.explanation.strip()
    target.skill = new_item.skill.strip()
    target.difficulty = new_item.difficulty
    target.cognitive_level = new_item.cognitive_level
    target.misconception_mappings = dict(new_item.misconception_mappings)
    target.answer_data = dict(new_item.answer_data or {})
    target.provenance = dict(new_item.provenance or {})

    db.add(
        QuestionHistory(
            board_code=board_code,
            curriculum_version=config.academic_year,
            grade_number=config.grade_number,
            subject_code=config.subject_code,
            chapter_name=config.chapter_name,
            topic_name=config.topic_name,
            skill=new_item.skill,
            question_hash=hash_prompt(new_item.question_text),
            normalized_prompt=normalize_prompt_text(new_item.question_text),
            assessment_id=assessment_id,
        )
    )
    db.flush()
    all_questions = list_questions(db, assessment_id)
    report = validate_assessment_questions(assessment, all_questions)
    assessment.status = "questions_ready" if report.is_valid else "needs_review"
    db.commit()
    db.refresh(target)
    return target, report


def update_question(
    db: Session,
    assessment_id: str,
    question_id: str,
    payload: QuestionUpdateRequest,
    *,
    current_user: User | None = None,
) -> tuple[AssessmentQuestion, ValidationReport]:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    question = get_question_or_raise(db, assessment_id, question_id)
    updates = payload.model_dump(exclude_unset=True)

    if "question_text" in updates and updates["question_text"] is not None:
        question.question_text = updates["question_text"].strip()
    if "options" in updates and updates["options"] is not None:
        question.options = {
            k.strip().upper(): str(v).strip() for k, v in updates["options"].items()
        }
    if "correct_option" in updates and updates["correct_option"] is not None:
        question.correct_option = updates["correct_option"].strip()
    if "explanation" in updates and updates["explanation"] is not None:
        question.explanation = updates["explanation"].strip()
    if "skill" in updates and updates["skill"] is not None:
        question.skill = updates["skill"].strip()
    if "difficulty" in updates and updates["difficulty"] is not None:
        question.difficulty = updates["difficulty"].strip().lower()
    if "answer_data" in updates and updates["answer_data"] is not None:
        question.answer_data = dict(updates["answer_data"])
    if "misconception_mappings" in updates and updates["misconception_mappings"] is not None:
        cleaned_misc = {
            k.strip().upper(): str(v).strip()
            for k, v in updates["misconception_mappings"].items()
        }
        if question.correct_option.upper() in {"A", "B", "C", "D"}:
            cleaned_misc[question.correct_option.upper()] = ""
        question.misconception_mappings = cleaned_misc
    elif "correct_option" in updates and question.correct_option.upper() in {"A", "B", "C", "D"}:
        existing_misc = dict(question.misconception_mappings or {})
        existing_misc[question.correct_option.upper()] = ""
        question.misconception_mappings = existing_misc

    db.flush()
    all_questions = list_questions(db, assessment_id)
    report = validate_assessment_questions(assessment, all_questions)
    assessment.status = "questions_ready" if report.is_valid else "needs_review"
    db.commit()
    db.refresh(question)
    return question, report


def delete_question(
    db: Session,
    assessment_id: str,
    question_id: str,
    *,
    current_user: User | None = None,
) -> ValidationReport:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    target = get_question_or_raise(db, assessment_id, question_id)
    db.delete(target)
    db.flush()

    remaining = list_questions(db, assessment_id)
    for idx, q in enumerate(remaining, start=1):
        q.question_order = 1000 + idx
    db.flush()
    for idx, q in enumerate(remaining, start=1):
        q.question_order = idx
    db.flush()

    report = validate_assessment_questions(assessment, remaining)
    assessment.status = (
        "draft_blueprint"
        if not remaining
        else ("questions_ready" if report.is_valid else "needs_review")
    )
    db.commit()
    return report


def validate_assessment(db: Session, assessment_id: str, *, current_user: User | None = None) -> ValidationReport:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    questions = list_questions(db, assessment_id)
    report = validate_assessment_questions(assessment, questions)
    if questions and assessment.status not in {"approved", "ready_to_print"}:
        assessment.status = "questions_ready" if report.is_valid else "needs_review"
        db.commit()
    return report


def approve_assessment(db: Session, assessment_id: str, *, current_user: User | None = None) -> Assessment:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    questions = list_questions(db, assessment_id)
    report = validate_assessment_questions(assessment, questions)
    if not report.is_valid:
        raise ValidationAppError(
            message="Please fix all validation issues before approving this assessment.",
            errors=[issue.model_dump() for issue in report.issues if issue.severity == "error"],
        )

    assessment.status = "approved"
    db.commit()
    db.refresh(assessment)
    return assessment
