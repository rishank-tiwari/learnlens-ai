"""Public curriculum lookup, official sources, and verification breakdown endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services import curriculum_service, curriculum_verification_service
from app.services.generator.question_types import list_question_type_specs
from app.services.generator.registry import build_default_registry

router = APIRouter(prefix="/curriculum", tags=["Curriculum"])


@router.get("/boards")
def get_boards(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    return curriculum_service.list_boards(db)


@router.get("/boards/{board_id}/grades")
def get_board_grades(
    board_id: str,
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.list_grades_for_board(db, board_id)


@router.get("/boards/{board_id}/grades/{grade_id}/subjects")
def get_board_grade_subjects(
    board_id: str,
    grade_id: str,
    stream_id: str | None = Query(default=None),
    academic_year: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.list_subjects_for_board_grade(
        db,
        board_id,
        grade_id,
        stream_id=stream_id,
        academic_year=academic_year,
    )


@router.get("/subjects/{subject_id}/chapters")
def get_subject_chapters(
    subject_id: str,
    board_id: str | None = Query(default=None),
    grade_id: str | None = Query(default=None),
    stream_id: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.list_chapters_for_subject(
        db,
        subject_id,
        board_id=board_id,
        grade_id=grade_id,
        stream_id=stream_id,
    )


@router.get("/chapters/{chapter_id}/topics")
def get_chapter_topics(
    chapter_id: str,
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.list_topics_for_chapter(db, chapter_id)


@router.get("/question-types")
def get_question_types() -> list[dict[str, object]]:
    return list_question_type_specs()


@router.get("/engines")
def get_registered_engines() -> list[dict[str, object]]:
    return build_default_registry().list_engines()


@router.get("/sources")
def get_official_sources(
    board_code: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_verification_service.list_official_sources(db, board_code=board_code)


@router.get("/verification-breakdown")
def get_verification_breakdown(
    board_code: str | None = Query(default=None),
    grade_number: int | None = Query(default=None, ge=1, le=12),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    return curriculum_verification_service.get_verification_breakdown(
        db, board_code=board_code, grade_number=grade_number
    )


@router.get("/board-summary")
def get_board_summary(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    return curriculum_service.get_board_summary(db)


@router.get("/coverage")
def get_coverage(
    board_code: str | None = Query(default=None),
    grade_number: int | None = Query(default=None, ge=1, le=12),
    academic_year: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict[str, object]]:
    return curriculum_service.get_coverage_report(
        db,
        board_code=board_code,
        grade_number=grade_number,
        academic_year=academic_year or None,
    )
