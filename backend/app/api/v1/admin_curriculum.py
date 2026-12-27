"""Curriculum administration endpoints for imports, extraction review, and verification.

NOTE: Before deploying LearnLens AI to a shared/public multi-user environment,
protect these routes with teacher/admin authentication and RBAC middleware.
"""

from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.core.security import require_admin_access
from app.db.session import get_db
from app.services import (
    curriculum_extraction_service,
    curriculum_import_service,
    curriculum_service,
    curriculum_verification_service,
)

router = APIRouter(
    prefix="/admin/curriculum",
    tags=["Curriculum Admin"],
    dependencies=[Depends(require_admin_access)],
)


class CurriculumImportRequest(BaseModel):
    source_format: str = Field(default="json", pattern="^(json|csv)$")
    pack_name: str | None = None
    pack: dict[str, Any] | None = None
    csv_text: str | None = Field(default=None, max_length=4_000_000)


class VerifyEvidenceRequest(BaseModel):
    verified_by: str = Field(min_length=1, max_length=120)
    official_source_id: str | None = None
    source_document: str | None = None
    page_references: str = Field(min_length=1, max_length=120)
    curriculum_version: str = Field(min_length=1, max_length=64)


class StatusUpdateRequest(BaseModel):
    entity_type: str = Field(pattern="^(chapter|topic|learning_outcome)$")
    entity_id: str
    verification_status: str
    reviewer: str | None = None


class StageExtractionRequest(BaseModel):
    source_format: str = Field(pattern="^(json|csv)$")
    content_text: str = Field(min_length=1, max_length=4_000_000)
    board_code: str = Field(min_length=2, max_length=32)
    grade_number: int = Field(ge=1, le=12)
    subject_code: str = Field(min_length=2, max_length=48)
    source_document: str = Field(min_length=1, max_length=300)
    academic_year: str = Field(default="2026-2027")
    official_source_id: str | None = None


class ReviewExtractionRequest(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    reviewed_by: str = Field(min_length=1, max_length=120)


@router.post("/import")
def import_curriculum_pack(
    payload: CurriculumImportRequest = Body(...),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if payload.source_format == "csv":
        log = curriculum_import_service.import_curriculum_csv_text(
            db, payload.csv_text or "", pack_name=payload.pack_name or "csv_upload"
        )
    else:
        log = curriculum_import_service.import_curriculum_pack_dict(
            db, payload.pack or {}, source_format="json"
        )
    return {
        "id": log.id,
        "pack_name": log.pack_name,
        "pack_version": log.pack_version,
        "source_format": log.source_format,
        "records_created": log.records_created,
        "records_updated": log.records_updated,
        "records_skipped": log.records_skipped,
        "status": log.status,
        "summary": log.summary,
        "imported_at": log.imported_at.isoformat(),
    }


@router.get("/import-history")
def get_import_history(
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.list_import_history(db, limit=limit)


@router.get("/coverage")
def get_admin_coverage(
    board_code: str | None = Query(default=None),
    grade_number: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.get_coverage_report(
        db, board_code=board_code, grade_number=grade_number
    )


@router.post("/extractions/stage")
def stage_extraction(
    payload: StageExtractionRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rows = curriculum_extraction_service.stage_json_or_csv_extraction(
        db,
        source_format=payload.source_format,
        content_text=payload.content_text,
        board_code=payload.board_code,
        grade_number=payload.grade_number,
        subject_code=payload.subject_code,
        source_document=payload.source_document,
        academic_year=payload.academic_year,
        official_source_id=payload.official_source_id,
    )
    return {"staged_count": len(rows), "review_status": "pending_review"}


@router.get("/extractions")
def list_extractions(
    review_status: str | None = Query(default=None),
    board_code: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=200),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_verification_service.list_extraction_queue(
        db, review_status=review_status, board_code=board_code, limit=limit
    )


@router.post("/extractions/{item_id}/review")
def review_extraction(
    item_id: str,
    payload: ReviewExtractionRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    row = curriculum_verification_service.review_extraction_item(
        db, item_id, decision=payload.decision, reviewed_by=payload.reviewed_by
    )
    return {
        "id": row.id,
        "review_status": row.review_status,
        "reviewed_by": row.reviewed_by,
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
    }


@router.post("/chapters/{chapter_id}/verify")
def verify_chapter(
    chapter_id: str,
    payload: VerifyEvidenceRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    ch = curriculum_verification_service.verify_chapter(
        db,
        chapter_id,
        verified_by=payload.verified_by,
        official_source_id=payload.official_source_id,
        source_document=payload.source_document,
        page_references=payload.page_references,
        curriculum_version=payload.curriculum_version,
    )
    return {
        "id": ch.id,
        "name": ch.name,
        "verification_status": ch.verification_status,
        "verified_by": ch.verified_by,
        "verified_at": ch.verified_at.isoformat() if ch.verified_at else None,
        "source_document": ch.source_document,
        "page_references": ch.page_references,
        "curriculum_version": ch.curriculum_version,
    }


@router.post("/topics/{topic_id}/verify")
def verify_topic(
    topic_id: str,
    payload: VerifyEvidenceRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    tp = curriculum_verification_service.verify_topic(
        db,
        topic_id,
        verified_by=payload.verified_by,
        official_source_id=payload.official_source_id,
        source_document=payload.source_document,
        page_references=payload.page_references,
        curriculum_version=payload.curriculum_version,
    )
    return {
        "id": tp.id,
        "name": tp.name,
        "chapter_id": tp.chapter_id,
        "verification_status": tp.verification_status,
        "verified_by": tp.verified_by,
        "verified_at": tp.verified_at.isoformat() if tp.verified_at else None,
        "source_document": tp.source_document,
        "page_references": tp.page_references,
        "curriculum_version": tp.curriculum_version,
    }


@router.post("/learning-outcomes/{lo_id}/verify")
def verify_learning_outcome(
    lo_id: str,
    payload: VerifyEvidenceRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    lo = curriculum_verification_service.verify_learning_outcome(
        db,
        lo_id,
        verified_by=payload.verified_by,
        official_source_id=payload.official_source_id,
        source_document=payload.source_document,
        page_references=payload.page_references,
        curriculum_version=payload.curriculum_version,
    )
    return {
        "id": lo.id,
        "code": lo.code,
        "verification_status": lo.verification_status,
        "verified_by": lo.verified_by,
        "verified_at": lo.verified_at.isoformat() if lo.verified_at else None,
        "source_document": lo.source_document,
        "page_references": lo.page_references,
        "curriculum_version": lo.curriculum_version,
    }


@router.patch("/status")
def update_verification_status(
    payload: StatusUpdateRequest,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return curriculum_verification_service.mark_record_status(
        db,
        payload.entity_type,
        payload.entity_id,
        payload.verification_status,
        reviewer=payload.reviewer,
    )
