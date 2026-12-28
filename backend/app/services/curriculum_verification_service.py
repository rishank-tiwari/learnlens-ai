"""Strict official curriculum source registry, human verification workflow, and cross-board alignment guards."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.assessment import Assessment
from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumExtractionItem,
    CurriculumVersion,
    Grade,
    LearningOutcome,
    OfficialSource,
    Subject,
    Topic,
)

SOURCES_SEED_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "curriculum_packs"
    / "official_sources_registry.json"
)

VALID_VERIFICATION_STATES = frozenset(
    {"NOT_AVAILABLE", "IN_PROGRESS", "IMPORTED", "VERIFIED", "OUTDATED"}
)


def seed_official_sources(db: Session) -> int:
    """Idempotently seed genuine official board/NCERT sources."""
    if not SOURCES_SEED_PATH.exists():
        return 0
    payload = json.loads(SOURCES_SEED_PATH.read_text(encoding="utf-8"))
    boards_by_code = {b.code: b for b in db.scalars(select(Board)).all()}
    created = 0
    for item in payload.get("sources", []):
        inst = str(item["institution"]).strip()
        title = str(item["document_title"]).strip()
        year = str(item["academic_year"]).strip()
        existing = db.scalar(
            select(OfficialSource).where(
                OfficialSource.institution == inst,
                OfficialSource.document_title == title,
                OfficialSource.academic_year == year,
            )
        )
        if existing:
            continue
        b_code = item.get("board_code")
        board = boards_by_code.get(str(b_code).upper()) if b_code else None
        db.add(
            OfficialSource(
                board_id=board.id if board else None,
                institution=inst,
                document_title=title,
                source_url=str(item["source_url"]).strip(),
                academic_year=year,
                grade_range=str(item.get("grade_range", "1-12")),
                subject_code=item.get("subject_code"),
                document_type=str(item.get("document_type", "portal")),
                local_file_path=item.get("local_file_path"),
                verification_status=str(item.get("verification_status", "IN_PROGRESS")),
                notes=item.get("notes"),
            )
        )
        created += 1
    if created:
        db.commit()
    return created


def list_official_sources(db: Session, board_code: str | None = None) -> list[dict[str, object]]:
    stmt = select(OfficialSource).order_by(OfficialSource.institution.asc(), OfficialSource.document_title.asc())
    boards_by_id = {b.id: b.code for b in db.scalars(select(Board)).all()}
    rows = list(db.scalars(stmt).all())
    out: list[dict[str, object]] = []
    for r in rows:
        bcode = boards_by_id.get(r.board_id) if r.board_id else "NATIONAL"
        if board_code and bcode not in {board_code.strip().upper(), "NATIONAL"}:
            continue
        out.append(
            {
                "id": r.id,
                "board_code": bcode,
                "institution": r.institution,
                "document_title": r.document_title,
                "source_url": r.source_url,
                "academic_year": r.academic_year,
                "grade_range": r.grade_range,
                "subject_code": r.subject_code,
                "document_type": r.document_type,
                "publication_year": r.publication_year,
                "curriculum_version": r.curriculum_version,
                "language": r.language,
                "last_checked_at": r.last_checked_at.isoformat() if r.last_checked_at else None,
                "local_file_path": r.local_file_path,
                "sha256_checksum": r.sha256_checksum,
                "verification_status": r.verification_status,
                "verified_by": r.verified_by,
                "verified_at": r.verified_at.isoformat() if r.verified_at else None,
                "notes": r.notes,
            }
        )
    return out


def _require_evidence(
    db: Session,
    *,
    verified_by: str,
    official_source_id: str | None,
    source_document: str | None,
    page_references: str | None,
    curriculum_version: str | None,
) -> tuple[str, OfficialSource | None, str, str, str]:
    reviewer = (verified_by or "").strip()
    pages = (page_references or "").strip()
    version = (curriculum_version or "").strip()
    src_obj = db.get(OfficialSource, official_source_id) if official_source_id else None
    doc = (source_document or (src_obj.document_title if src_obj else "")).strip()

    missing: list[str] = []
    if not reviewer:
        missing.append("verified_by")
    if not src_obj and not doc:
        missing.append("official_source_id or source_document")
    if official_source_id and not src_obj:
        raise ValidationAppError("The referenced official source does not exist in the registry.")
    if not pages:
        missing.append("page_references")
    if not version:
        missing.append("curriculum_version")
    if missing:
        raise ValidationAppError(
            f"Cannot mark record VERIFIED without authoritative evidence. Missing: {', '.join(missing)}."
        )
    return reviewer, src_obj, doc, pages, version


def verify_chapter(
    db: Session,
    chapter_id: str,
    *,
    verified_by: str,
    official_source_id: str | None = None,
    source_document: str | None = None,
    page_references: str | None = None,
    curriculum_version: str | None = None,
) -> Chapter:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise NotFoundError("Chapter not found.")
    reviewer, src_obj, doc, pages, version = _require_evidence(
        db,
        verified_by=verified_by,
        official_source_id=official_source_id,
        source_document=source_document,
        page_references=page_references,
        curriculum_version=curriculum_version,
    )
    now = datetime.now(timezone.utc)
    chapter.verification_status = "VERIFIED"
    chapter.verified_by = reviewer
    chapter.verified_at = now
    chapter.source_document = doc
    chapter.page_references = pages
    chapter.curriculum_version = version
    chapter.official_source_id = src_obj.id if src_obj else None
    db.commit()
    db.refresh(chapter)
    return chapter


def verify_topic(
    db: Session,
    topic_id: str,
    *,
    verified_by: str,
    official_source_id: str | None = None,
    source_document: str | None = None,
    page_references: str | None = None,
    curriculum_version: str | None = None,
) -> Topic:
    topic = db.get(Topic, topic_id)
    if not topic:
        raise NotFoundError("Topic not found.")
    reviewer, src_obj, doc, pages, version = _require_evidence(
        db,
        verified_by=verified_by,
        official_source_id=official_source_id,
        source_document=source_document,
        page_references=page_references,
        curriculum_version=curriculum_version,
    )
    now = datetime.now(timezone.utc)
    topic.verification_status = "VERIFIED"
    topic.verified_by = reviewer
    topic.verified_at = now
    topic.source_document = doc
    topic.page_references = pages
    topic.curriculum_version = version
    topic.official_source_id = src_obj.id if src_obj else None
    db.commit()
    db.refresh(topic)
    return topic


def verify_learning_outcome(
    db: Session,
    lo_id: str,
    *,
    verified_by: str,
    official_source_id: str | None = None,
    source_document: str | None = None,
    page_references: str | None = None,
    curriculum_version: str | None = None,
) -> LearningOutcome:
    lo = db.get(LearningOutcome, lo_id)
    if not lo:
        raise NotFoundError("Learning outcome not found.")
    reviewer, src_obj, doc, pages, version = _require_evidence(
        db,
        verified_by=verified_by,
        official_source_id=official_source_id,
        source_document=source_document,
        page_references=page_references,
        curriculum_version=curriculum_version,
    )
    now = datetime.now(timezone.utc)
    lo.verification_status = "VERIFIED"
    lo.verified_by = reviewer
    lo.verified_at = now
    lo.source_document = doc
    lo.page_references = pages
    lo.curriculum_version = version
    lo.official_source_id = src_obj.id if src_obj else None
    db.commit()
    db.refresh(lo)
    return lo


def mark_record_status(
    db: Session,
    entity_type: str,
    entity_id: str,
    new_status: str,
    *,
    reviewer: str | None = None,
) -> dict[str, object]:
    st = new_status.strip().upper()
    if st not in VALID_VERIFICATION_STATES:
        raise ValidationAppError(f"Unsupported status '{new_status}'.")
    if st == "VERIFIED":
        raise ValidationAppError(
            "Use the dedicated /verify endpoint with authoritative source evidence to mark a record VERIFIED."
        )
    model_map = {"chapter": Chapter, "topic": Topic, "learning_outcome": LearningOutcome}
    model = model_map.get(entity_type)
    if model is None:
        raise ValidationAppError("entity_type must be chapter, topic, or learning_outcome.")
    obj = db.get(model, entity_id)
    if not obj:
        raise NotFoundError(f"{entity_type} not found.")
    obj.verification_status = st
    if reviewer:
        obj.verified_by = reviewer.strip()
    db.commit()
    return {"entity_type": entity_type, "id": entity_id, "verification_status": st}


def list_extraction_queue(
    db: Session,
    *,
    review_status: str | None = None,
    board_code: str | None = None,
    limit: int = 100,
) -> list[dict[str, object]]:
    stmt = select(CurriculumExtractionItem).order_by(CurriculumExtractionItem.created_at.desc()).limit(limit)
    if review_status:
        stmt = stmt.where(CurriculumExtractionItem.review_status == review_status)
    if board_code:
        stmt = stmt.where(CurriculumExtractionItem.board_code == board_code.strip().upper())
    rows = list(db.scalars(stmt).all())
    return [
        {
            "id": r.id,
            "board_code": r.board_code,
            "grade_number": r.grade_number,
            "subject_code": r.subject_code,
            "chapter_number": r.chapter_number,
            "chapter_name": r.chapter_name,
            "topic_name": r.topic_name,
            "learning_outcome_code": r.learning_outcome_code,
            "learning_outcome_text": r.learning_outcome_text,
            "skill_name": r.skill_name,
            "academic_year": r.academic_year,
            "source_document": r.source_document,
            "page_references": r.page_references,
            "raw_excerpt": r.raw_excerpt,
            "extraction_method": r.extraction_method,
            "needs_human_review": r.needs_human_review,
            "review_status": r.review_status,
            "reviewed_by": r.reviewed_by,
            "reviewed_at": r.reviewed_at.isoformat() if r.reviewed_at else None,
        }
        for r in rows
    ]


def review_extraction_item(
    db: Session,
    item_id: str,
    *,
    decision: str,
    reviewed_by: str,
) -> CurriculumExtractionItem:
    item = db.get(CurriculumExtractionItem, item_id)
    if not item:
        raise NotFoundError("Extraction item not found.")
    dec = decision.strip().lower()
    if dec not in {"approved", "rejected"}:
        raise ValidationAppError("Decision must be 'approved' or 'rejected'.")
    if not (reviewed_by or "").strip():
        raise ValidationAppError("A reviewer name or identifier is required.")
    item.review_status = dec
    item.needs_human_review = False
    item.reviewed_by = reviewed_by.strip()
    item.reviewed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return item


def validate_assessment_curriculum_alignment(
    db: Session,
    *,
    board_id: str | None = None,
    curriculum_version_id: str | None = None,
    grade_id: str | None = None,
    stream_id: str | None = None,
    subject_id: str | None = None,
    chapter_id: str | None = None,
    topic_id: str | None = None,
) -> dict[str, object]:
    """Enforce strict board/grade/subject/chapter/topic/version isolation (zero cross-board leakage)."""
    chapter_obj = None
    bs_obj = None

    if chapter_id:
        chapter_obj = db.scalar(
            select(Chapter)
            .options(joinedload(Chapter.board_subject))
            .where(Chapter.id == chapter_id)
        )
        if not chapter_obj:
            raise ValidationAppError("The selected chapter does not exist.")
        bs_obj = chapter_obj.board_subject

        if board_id and bs_obj.board_id != board_id:
            ch_board = db.get(Board, bs_obj.board_id)
            req_board = db.get(Board, board_id)
            raise ValidationAppError(
                f"Cross-board curriculum mismatch: chapter '{chapter_obj.name}' belongs to "
                f"{ch_board.code if ch_board else 'another board'}, not "
                f"{req_board.code if req_board else board_id}."
            )
        if grade_id and bs_obj.grade_id != grade_id:
            raise ValidationAppError(
                f"Grade mismatch: chapter '{chapter_obj.name}' does not belong to the selected class."
            )
        if subject_id and bs_obj.subject_id != subject_id:
            raise ValidationAppError(
                f"Subject mismatch: chapter '{chapter_obj.name}' does not belong to the selected subject."
            )
        if curriculum_version_id and bs_obj.curriculum_version_id != curriculum_version_id:
            raise ValidationAppError(
                f"Curriculum version mismatch: chapter '{chapter_obj.name}' belongs to a different academic year or syllabus version."
            )
        if stream_id and bs_obj.stream_id and bs_obj.stream_id != stream_id:
            raise ValidationAppError(
                f"Stream mismatch: chapter '{chapter_obj.name}' belongs to a different academic stream."
            )

    if topic_id:
        topic_obj = db.get(Topic, topic_id)
        if not topic_obj:
            raise ValidationAppError("The selected topic does not exist.")
        if chapter_id and topic_obj.chapter_id != chapter_id:
            raise ValidationAppError(
                f"Topic '{topic_obj.name}' does not belong to the selected chapter."
            )
        if not chapter_obj:
            parent_ch = db.scalar(
                select(Chapter)
                .options(joinedload(Chapter.board_subject))
                .where(Chapter.id == topic_obj.chapter_id)
            )
            if parent_ch and board_id and parent_ch.board_subject.board_id != board_id:
                raise ValidationAppError(
                    f"Cross-board curriculum mismatch: topic '{topic_obj.name}' belongs to a different board."
                )

    if board_id and grade_id and subject_id and not chapter_id:
        exists_bs = db.scalar(
            select(BoardSubject.id).where(
                BoardSubject.board_id == board_id,
                BoardSubject.grade_id == grade_id,
                BoardSubject.subject_id == subject_id,
                BoardSubject.availability_status == "available",
            )
        )
        if not exists_bs:
            b = db.get(Board, board_id)
            g = db.get(Grade, grade_id)
            s = db.get(Subject, subject_id)
            raise ValidationAppError(
                f"Subject '{s.name if s else subject_id}' is not mapped for "
                f"{b.code if b else board_id} {g.name if g else grade_id}."
            )

    topic_ref = db.get(Topic, topic_id) if topic_id else None
    ver_lo_codes: list[str] = []
    if topic_ref:
        ver_lo_codes = list(
            db.scalars(
                select(LearningOutcome.code).where(
                    LearningOutcome.topic_id == topic_ref.id,
                    LearningOutcome.verification_status == "VERIFIED",
                )
            ).all()
        )
    return {
        "aligned": True,
        "chapter_verification_status": chapter_obj.verification_status if chapter_obj else None,
        "chapter_source_document": chapter_obj.source_document if chapter_obj else None,
        "chapter_page_references": chapter_obj.page_references if chapter_obj else None,
        "chapter_curriculum_version": (
            chapter_obj.curriculum_version
            if chapter_obj and chapter_obj.curriculum_version
            else None
        ),
        "topic_verification_status": topic_ref.verification_status if topic_ref else None,
        "topic_source_document": topic_ref.source_document if topic_ref else None,
        "topic_page_references": topic_ref.page_references if topic_ref else None,
        "verified_learning_outcome_codes": ver_lo_codes,
    }


def get_verification_breakdown(
    db: Session,
    *,
    board_code: str | None = None,
    grade_number: int | None = None,
) -> dict[str, object]:
    """Return strictly honest separate status counts for chapters, topics, and learning outcomes."""
    states = ("VERIFIED", "IMPORTED", "IN_PROGRESS", "OUTDATED", "NOT_AVAILABLE")

    def _base_ch():
        q = (
            select(Chapter.verification_status, func.count(Chapter.id))
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
        )
        if board_code:
            q = q.join(Board, BoardSubject.board_id == Board.id).where(Board.code == board_code.strip().upper())
        if grade_number is not None:
            q = q.join(Grade, BoardSubject.grade_id == Grade.id).where(Grade.grade_number == grade_number)
        return dict(db.execute(q.group_by(Chapter.verification_status)).all())

    def _base_tp():
        q = (
            select(Topic.verification_status, func.count(Topic.id))
            .join(Chapter, Topic.chapter_id == Chapter.id)
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
        )
        if board_code:
            q = q.join(Board, BoardSubject.board_id == Board.id).where(Board.code == board_code.strip().upper())
        if grade_number is not None:
            q = q.join(Grade, BoardSubject.grade_id == Grade.id).where(Grade.grade_number == grade_number)
        return dict(db.execute(q.group_by(Topic.verification_status)).all())

    def _base_lo():
        q = (
            select(LearningOutcome.verification_status, func.count(LearningOutcome.id))
            .join(Topic, LearningOutcome.topic_id == Topic.id)
            .join(Chapter, Topic.chapter_id == Chapter.id)
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
        )
        if board_code:
            q = q.join(Board, BoardSubject.board_id == Board.id).where(Board.code == board_code.strip().upper())
        if grade_number is not None:
            q = q.join(Grade, BoardSubject.grade_id == Grade.id).where(Grade.grade_number == grade_number)
        return dict(db.execute(q.group_by(LearningOutcome.verification_status)).all())

    ch_map = _base_ch()
    tp_map = _base_tp()
    lo_map = _base_lo()
    pending_extractions = int(
        db.scalar(
            select(func.count(CurriculumExtractionItem.id)).where(
                CurriculumExtractionItem.review_status == "pending_review"
            )
        )
        or 0
    )
    return {
        "board_code": board_code.strip().upper() if board_code else "ALL",
        "grade_number": grade_number,
        "chapters": {s: int(ch_map.get(s, 0)) for s in states},
        "topics": {s: int(tp_map.get(s, 0)) for s in states},
        "learning_outcomes": {s: int(lo_map.get(s, 0)) for s in states},
        "pending_human_reviews": pending_extractions,
    }


def verify_assessment_curriculum_or_raise(db: Session, assessment: Assessment) -> dict[str, object]:
    return validate_assessment_curriculum_alignment(
        db,
        board_id=assessment.board_id,
        curriculum_version_id=assessment.curriculum_version_id,
        grade_id=assessment.grade_id,
        stream_id=assessment.stream_id,
        subject_id=assessment.subject_id,
        chapter_id=assessment.chapter_id,
        topic_id=assessment.topic_id,
    )
