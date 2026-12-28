"""Read queries and honest coverage reporting for the curriculum hierarchy."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import NotFoundError
from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumImportLog,
    CurriculumVersion,
    Grade,
    LearningOutcome,
    LearningOutcomeSkill,
    QuestionTemplate,
    Skill,
    Stream,
    Subject,
    Topic,
)
from app.services.generator.registry import build_default_registry


def list_boards(db: Session) -> list[dict[str, object]]:
    boards = list(db.scalars(select(Board).where(Board.is_active.is_(True)).order_by(Board.code.asc())).all())
    versions_by_board: dict[str, list[dict[str, object]]] = {}
    for cv in db.scalars(select(CurriculumVersion).order_by(CurriculumVersion.academic_year.desc())).all():
        versions_by_board.setdefault(cv.board_id, []).append(
            {
                "id": cv.id,
                "academic_year": cv.academic_year,
                "version": cv.version,
                "source_institution": cv.source_institution,
                "verification_status": cv.verification_status,
            }
        )
    return [
        {
            "id": b.id,
            "code": b.code,
            "name": b.name,
            "board_type": b.board_type,
            "country": b.country,
            "state": b.state,
            "notes": b.notes,
            "curriculum_versions": versions_by_board.get(b.id, []),
        }
        for b in boards
    ]


def list_grades_for_board(db: Session, board_id: str) -> list[dict[str, object]]:
    board = db.get(Board, board_id)
    if not board:
        raise NotFoundError("We could not find that education board.")
    grade_ids = set(
        db.scalars(select(BoardSubject.grade_id).where(BoardSubject.board_id == board_id)).all()
    )
    grades = list(db.scalars(select(Grade).where(Grade.id.in_(grade_ids)).order_by(Grade.grade_number.asc())).all()) if grade_ids else []
    streams = list(db.scalars(select(Stream).order_by(Stream.code.asc())).all())
    return [
        {
            "id": g.id,
            "grade_number": g.grade_number,
            "name": g.name,
            "requires_stream": g.grade_number >= 11,
            "available_streams": (
                [{"id": s.id, "code": s.code, "name": s.name} for s in streams]
                if g.grade_number >= 11
                else []
            ),
        }
        for g in grades
    ]


def list_subjects_for_board_grade(
    db: Session,
    board_id: str,
    grade_id: str,
    *,
    stream_id: str | None = None,
    academic_year: str | None = None,
) -> list[dict[str, object]]:
    stmt = (
        select(BoardSubject)
        .options(
            joinedload(BoardSubject.subject),
            joinedload(BoardSubject.stream),
            joinedload(BoardSubject.curriculum_version),
        )
        .where(
            BoardSubject.board_id == board_id,
            BoardSubject.grade_id == grade_id,
            BoardSubject.availability_status == "available",
        )
    )
    if stream_id:
        stmt = stmt.where(BoardSubject.stream_id == stream_id)
    if academic_year:
        stmt = stmt.join(CurriculumVersion, BoardSubject.curriculum_version_id == CurriculumVersion.id).where(
            CurriculumVersion.academic_year == academic_year
        )
    rows = list(db.scalars(stmt).unique().all())
    reg = build_default_registry()
    engine_types = {e["engine_key"]: e["supported_question_types"] for e in reg.list_engines()}

    out: list[dict[str, object]] = []
    seen: set[tuple[str, str | None]] = set()
    for bs in sorted(rows, key=lambda r: r.subject.name):
        dedupe = (bs.subject_id, bs.stream_id)
        if dedupe in seen:
            continue
        seen.add(dedupe)
        out.append(
            {
                "board_subject_id": bs.id,
                "subject_id": bs.subject_id,
                "code": bs.subject.code,
                "name": bs.subject.name,
                "name_local": bs.subject.name_local,
                "subject_category": bs.subject.subject_category,
                "engine_key": bs.subject.engine_key,
                "stream_id": bs.stream_id,
                "stream_name": bs.stream.name if bs.stream else None,
                "curriculum_version_id": bs.curriculum_version_id,
                "academic_year": bs.curriculum_version.academic_year,
                "coverage_status": bs.coverage_status,
                "supported_question_types": engine_types.get(bs.subject.engine_key, ["mcq_single"]),
            }
        )
    return out


def list_chapters_for_subject(
    db: Session,
    subject_id: str,
    *,
    board_id: str | None = None,
    grade_id: str | None = None,
    stream_id: str | None = None,
) -> list[dict[str, object]]:
    bs_stmt = select(BoardSubject.id).where(BoardSubject.subject_id == subject_id)
    if board_id:
        bs_stmt = bs_stmt.where(BoardSubject.board_id == board_id)
    if grade_id:
        bs_stmt = bs_stmt.where(BoardSubject.grade_id == grade_id)
    if stream_id:
        bs_stmt = bs_stmt.where(BoardSubject.stream_id == stream_id)
    bs_ids = list(db.scalars(bs_stmt).all())
    if not bs_ids:
        return []
    chapters = list(
        db.scalars(
            select(Chapter)
            .options(joinedload(Chapter.board_subject).joinedload(BoardSubject.curriculum_version))
            .where(Chapter.board_subject_id.in_(bs_ids))
            .order_by(Chapter.chapter_number.asc())
        ).unique().all()
    )
    out: list[dict[str, object]] = []
    seen: set[tuple[int, str, str]] = set()
    for ch in chapters:
        cv = ch.board_subject.curriculum_version
        key = (ch.chapter_number, ch.name, cv.version)
        if key in seen:
            continue
        seen.add(key)
        out.append(
            {
                "id": ch.id,
                "board_subject_id": ch.board_subject_id,
                "chapter_number": ch.chapter_number,
                "name": ch.name,
                "name_local": ch.name_local,
                "academic_year": cv.academic_year,
                "curriculum_version_id": cv.id,
                "curriculum_version": ch.curriculum_version or cv.version,
                "source_reference": ch.source_reference,
                "source_document": ch.source_document,
                "page_references": ch.page_references,
                "official_source_id": ch.official_source_id,
                "verification_status": ch.verification_status,
            }
        )
    return out


def list_topics_for_chapter(db: Session, chapter_id: str) -> list[dict[str, object]]:
    chapter = db.get(Chapter, chapter_id)
    if not chapter:
        raise NotFoundError("We could not find that curriculum chapter.")
    topics = list(
        db.scalars(select(Topic).where(Topic.chapter_id == chapter_id).order_by(Topic.name.asc())).all()
    )
    out: list[dict[str, object]] = []
    for tp in topics:
        los = list(
            db.scalars(
                select(LearningOutcome).where(LearningOutcome.topic_id == tp.id)
            ).all()
        )
        skill_names: list[str] = []
        seen_sk: set[str] = set()
        for lo in los:
            links = db.scalars(
                select(Skill.name)
                .join(LearningOutcomeSkill, LearningOutcomeSkill.skill_id == Skill.id)
                .where(LearningOutcomeSkill.learning_outcome_id == lo.id)
            ).all()
            for sn in links:
                if sn not in seen_sk:
                    seen_sk.add(sn)
                    skill_names.append(sn)
        out.append(
            {
                "id": tp.id,
                "chapter_id": tp.chapter_id,
                "name": tp.name,
                "name_local": tp.name_local,
                "verification_status": tp.verification_status,
                "learning_outcomes": [
                    {
                        "id": lo.id,
                        "code": lo.code,
                        "description": lo.description,
                        "cognitive_level": lo.cognitive_level,
                        "verification_status": lo.verification_status,
                    }
                    for lo in los
                ],
                "skills": skill_names,
            }
        )
    return out


def get_coverage_report(
    db: Session,
    *,
    board_code: str | None = None,
    grade_number: int | None = None,
    academic_year: str | None = None,
) -> list[dict[str, object]]:
    stmt = select(BoardSubject).options(
        joinedload(BoardSubject.board),
        joinedload(BoardSubject.curriculum_version),
        joinedload(BoardSubject.grade),
        joinedload(BoardSubject.stream),
        joinedload(BoardSubject.subject),
    )
    if board_code:
        stmt = stmt.join(Board, BoardSubject.board_id == Board.id).where(Board.code == board_code.strip().upper())
    if grade_number is not None:
        stmt = stmt.join(Grade, BoardSubject.grade_id == Grade.id).where(Grade.grade_number == grade_number)
    if academic_year:
        stmt = stmt.join(CurriculumVersion, BoardSubject.curriculum_version_id == CurriculumVersion.id).where(CurriculumVersion.academic_year == academic_year)

    rows = list(db.scalars(stmt).unique().all())
    ch_counts = dict(
        db.execute(select(Chapter.board_subject_id, func.count(Chapter.id)).group_by(Chapter.board_subject_id)).all()
    )
    tp_counts = dict(
        db.execute(
            select(Chapter.board_subject_id, func.count(Topic.id))
            .join(Topic, Topic.chapter_id == Chapter.id)
            .group_by(Chapter.board_subject_id)
        ).all()
    )
    lo_verified_counts = dict(
        db.execute(
            select(Chapter.board_subject_id, func.count(LearningOutcome.id))
            .join(Topic, Topic.chapter_id == Chapter.id)
            .join(LearningOutcome, LearningOutcome.topic_id == Topic.id)
            .where(LearningOutcome.verification_status == "VERIFIED")
            .group_by(Chapter.board_subject_id)
        ).all()
    )
    tpl_counts = dict(
        db.execute(select(QuestionTemplate.subject_id, func.count(QuestionTemplate.id)).group_by(QuestionTemplate.subject_id)).all()
    )
    reg = build_default_registry()
    engine_types = {e["engine_key"]: e["supported_question_types"] for e in reg.list_engines()}

    report: list[dict[str, object]] = []
    for bs in sorted(rows, key=lambda r: (r.board.code, r.grade.grade_number, r.stream.name if r.stream else "", r.subject.name)):
        ch_c = int(ch_counts.get(bs.id, 0))
        tp_c = int(tp_counts.get(bs.id, 0))
        lo_v = int(lo_verified_counts.get(bs.id, 0))
        report.append(
            {
                "board_subject_id": bs.id,
                "board_code": bs.board.code,
                "board_name": bs.board.name,
                "academic_year": bs.curriculum_version.academic_year,
                "curriculum_version": bs.curriculum_version.version,
                "grade_number": bs.grade.grade_number,
                "grade_name": bs.grade.name,
                "stream_name": bs.stream.name if bs.stream else None,
                "subject_code": bs.subject.code,
                "subject_name": bs.subject.name,
                "engine_key": bs.subject.engine_key,
                "chapter_count": ch_c,
                "topic_count": tp_c,
                "verified_learning_outcomes": lo_v,
                "template_count": int(tpl_counts.get(bs.subject_id, 0)),
                "supported_question_types": engine_types.get(bs.subject.engine_key, ["mcq_single"]),
                "coverage_status": bs.coverage_status if ch_c > 0 else "IN_PROGRESS",
                "source_reference": bs.source_reference,
            }
        )
    return report


def list_import_history(db: Session, limit: int = 50) -> list[dict[str, object]]:
    logs = list(
        db.scalars(
            select(CurriculumImportLog)
            .order_by(CurriculumImportLog.imported_at.desc())
            .limit(limit)
        ).all()
    )
    return [
        {
            "id": l.id,
            "pack_name": l.pack_name,
            "pack_version": l.pack_version,
            "source_format": l.source_format,
            "records_created": l.records_created,
            "records_updated": l.records_updated,
            "records_skipped": l.records_skipped,
            "status": l.status,
            "summary": l.summary,
            "imported_at": l.imported_at.isoformat(),
        }
        for l in logs
    ]


def get_board_summary(db: Session) -> list[dict[str, object]]:
    """Return honest board-wise verified vs imported vs pending coverage summary."""
    from app.models.curriculum import OfficialSource

    boards = list(db.scalars(select(Board).where(Board.is_active.is_(True)).order_by(Board.code.asc())).all())
    ch_rows = db.execute(
        select(BoardSubject.board_id, Chapter.verification_status, func.count(Chapter.id))
        .join(Chapter, Chapter.board_subject_id == BoardSubject.id)
        .group_by(BoardSubject.board_id, Chapter.verification_status)
    ).all()
    tp_ver = dict(
        db.execute(
            select(BoardSubject.board_id, func.count(Topic.id))
            .join(Chapter, Chapter.board_subject_id == BoardSubject.id)
            .join(Topic, Topic.chapter_id == Chapter.id)
            .where(Topic.verification_status == "VERIFIED")
            .group_by(BoardSubject.board_id)
        ).all()
    )
    lo_ver = dict(
        db.execute(
            select(BoardSubject.board_id, func.count(LearningOutcome.id))
            .join(Chapter, Chapter.board_subject_id == BoardSubject.id)
            .join(Topic, Topic.chapter_id == Chapter.id)
            .join(LearningOutcome, LearningOutcome.topic_id == Topic.id)
            .where(LearningOutcome.verification_status == "VERIFIED")
            .group_by(BoardSubject.board_id)
        ).all()
    )
    src_tot = dict(db.execute(select(OfficialSource.board_id, func.count(OfficialSource.id)).group_by(OfficialSource.board_id)).all())
    src_ver = dict(db.execute(select(OfficialSource.board_id, func.count(OfficialSource.id)).where(OfficialSource.verification_status == "VERIFIED").group_by(OfficialSource.board_id)).all())
    versions_by_board: dict[str, list[dict[str, str]]] = {}
    for cv in db.scalars(select(CurriculumVersion).order_by(CurriculumVersion.academic_year.desc(), CurriculumVersion.version.asc())).all():
        versions_by_board.setdefault(cv.board_id, []).append(
            {"academic_year": cv.academic_year, "version": cv.version, "verification_status": cv.verification_status}
        )

    ch_map: dict[str, dict[str, int]] = {}
    for bid, st, cnt in ch_rows:
        ch_map.setdefault(bid, {})[str(st)] = int(cnt)

    out: list[dict[str, object]] = []
    for b in boards:
        counts = ch_map.get(b.id, {})
        ver = counts.get("VERIFIED", 0)
        imp = counts.get("IMPORTED", 0)
        inp = counts.get("IN_PROGRESS", 0)
        outd = counts.get("OUTDATED", 0)
        na = counts.get("NOT_AVAILABLE", 0)
        total = ver + imp + inp + outd + na
        out.append(
            {
                "board_id": b.id,
                "board_code": b.code,
                "board_name": b.name,
                "board_type": b.board_type,
                "total_chapters": total,
                "verified_chapters": ver,
                "imported_chapters": imp,
                "in_progress_chapters": inp,
                "outdated_chapters": outd,
                "not_available_chapters": na,
                "verified_pct": round((ver / total) * 100.0, 1) if total > 0 else 0.0,
                "verified_topics": int(tp_ver.get(b.id, 0)),
                "verified_learning_outcomes": int(lo_ver.get(b.id, 0)),
                "official_source_count": int(src_tot.get(b.id, 0)),
                "verified_source_count": int(src_ver.get(b.id, 0)),
                "missing_verified_sources": int(src_ver.get(b.id, 0)) == 0,
                "curriculum_versions": versions_by_board.get(b.id, []),
            }
        )
    return out
