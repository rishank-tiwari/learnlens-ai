"""Tests for idempotent natural-key synchronization of verified CBSE Class 5 Math pilot."""

from pathlib import Path
import sys

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import sync_cbse_class5_math as sync_mod

from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumImportLog,
    CurriculumVersion,
    Grade,
    LearningOutcome,
    OfficialSource,
    Subject,
    Topic,
)
from app.services.curriculum_import_service import ensure_default_curriculum_seeded
from app.services.curriculum_verification_service import seed_official_sources


def _sample_pilot() -> dict:
    return {
        "sources": [
            {
                "id": "local-src-lo",
                "board_id": None,
                "institution": "National Council of Educational Research and Training (NCERT)",
                "document_title": "Learning Outcomes at the Elementary Stage (tilops101.pdf)",
                "source_url": "https://ncert.nic.in/pdf/publication/otherpublications/tilops101.pdf",
                "academic_year": "2017-active",
                "grade_range": "1-8",
                "subject_name": "Mathematics",
                "document_type": "learning_outcomes",
                "verification_status": "VERIFIED",
                "verified_by": "pilot",
                "verified_at": "2026-12-20T00:00:00+00:00",
                "notes": "Official NCERT LO PDF",
            },
            {
                "id": "local-src-mm",
                "board_id": "local-cbse",
                "institution": "National Council of Educational Research and Training (NCERT)",
                "document_title": "Math-Magic Book 5 — Textbook in Mathematics for Class V (Preliminaries & Contents)",
                "source_url": "https://ncert.nic.in/textbook/pdf/eemh1ps.pdf",
                "academic_year": "2024-2025",
                "grade_range": "5",
                "subject_name": "Mathematics",
                "document_type": "textbook",
                "verification_status": "VERIFIED",
                "verified_by": "pilot",
                "verified_at": "2026-12-20T00:00:00+00:00",
                "notes": "Official NCERT textbook",
            },
        ],
        "chapters": [
            {
                "id": "local-ch-1",
                "chapter_number": 1,
                "name": "The Fish Tale",
                "name_local": None,
                "source_reference": "Math-Magic Book 5",
                "official_source_id": "local-src-lo",
                "source_document": "tilops101.pdf",
                "page_references": "p. 64 (PDF p. 82)",
                "curriculum_version": "CBSE-NCERT-Class5-Math-Magic-LO2017",
                "verified_by": "pilot",
                "verified_at": "2026-12-20T00:00:00+00:00",
            },
        ],
        "topics": [
            {
                "id": "local-tp-1",
                "chapter_id": "local-ch-1",
                "name": "Large Numbers & Operations",
                "name_local": None,
                "official_source_id": "local-src-mm",
                "source_document": "eemh1ps.pdf",
                "page_references": "Math-Magic pp. 1–15 (TOC PDF p. 6)",
                "curriculum_version": "CBSE-NCERT-Class5-Math-Magic-LO2017",
                "verified_by": "pilot",
                "verified_at": "2026-12-20T00:00:00+00:00",
            },
        ],
        "learning_outcomes": [
            {
                "id": "local-lo-1",
                "topic_id": "local-tp-1",
                "code": "CBSE-NCERT-5M-LO1",
                "description": "Reads and writes numbers bigger than 1000.",
                "cognitive_level": "understanding",
                "official_source_id": "local-src-lo",
                "source_document": "tilops101.pdf",
                "page_references": "p. 64 (PDF p. 82)",
                "curriculum_version": "CBSE-NCERT-Class5-Math-Magic-LO2017",
                "verified_by": "pilot",
                "verified_at": "2026-12-20T00:00:00+00:00",
            },
        ],
        "lo_skill_links": [
            {
                "learning_outcome_id": "local-lo-1",
                "skill_code": "skl_large_numbers",
                "skill_name": "Large Numbers",
            }
        ],
    }


def test_dry_run_makes_zero_writes_and_preserves_v1_chapters(db_session_factory):
    with db_session_factory() as db:
        ensure_default_curriculum_seeded(db)
        seed_official_sources(db)
        before_ch = db.scalar(select(func.count(Chapter.id)))
        before_ver = db.scalar(select(func.count(Chapter.id)).where(Chapter.verification_status == "VERIFIED"))
        assert before_ver == 0

        report = sync_mod.sync_verified_cbse_c5_math(db, _sample_pilot(), dry_run=True)
        assert report.dry_run is True
        assert report.official_sources_inserted == 1
        assert report.official_sources_upgraded == 1
        assert report.chapters_inserted == 1
        assert report.existing_cbse_c5_math_preserved == 3
        assert report.conflicts == []

        assert db.scalar(select(func.count(Chapter.id))) == before_ch
        assert db.scalar(select(func.count(Chapter.id)).where(Chapter.verification_status == "VERIFIED")) == 0


def test_apply_sync_is_idempotent_preserves_gseb_and_records_audit(db_session_factory):
    with db_session_factory() as db:
        ensure_default_curriculum_seeded(db)
        seed_official_sources(db)
        before_gseb_ch = db.scalar(
            select(func.count(Chapter.id))
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
            .join(Board, BoardSubject.board_id == Board.id)
            .where(Board.code == "GSEB")
        )
        before_v1_imported = db.scalar(
            select(func.count(Chapter.id))
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
            .join(Board, BoardSubject.board_id == Board.id)
            .join(Grade, BoardSubject.grade_id == Grade.id)
            .join(Subject, BoardSubject.subject_id == Subject.id)
            .where(Board.code == "CBSE", Grade.grade_number == 5, Subject.code == "MATH", Chapter.verification_status == "IMPORTED")
        )

        # Apply #1
        r1 = sync_mod.sync_verified_cbse_c5_math(
            db, _sample_pilot(), dry_run=False, verifier_label_override="admin@test.edu"
        )
        assert r1.chapters_inserted == 1
        assert r1.topics_inserted == 1
        assert r1.los_inserted == 1
        assert r1.official_sources_inserted == 1
        assert r1.official_sources_upgraded == 1

        # Existing v1.0 IMPORTED chapters and ALL GSEB chapters untouched
        after_v1_imported = db.scalar(
            select(func.count(Chapter.id))
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
            .join(Board, BoardSubject.board_id == Board.id)
            .join(Grade, BoardSubject.grade_id == Grade.id)
            .join(Subject, BoardSubject.subject_id == Subject.id)
            .where(Board.code == "CBSE", Grade.grade_number == 5, Subject.code == "MATH", Chapter.verification_status == "IMPORTED")
        )
        assert after_v1_imported == before_v1_imported == 3
        after_gseb_ver = db.scalar(
            select(func.count(Chapter.id))
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
            .join(Board, BoardSubject.board_id == Board.id)
            .where(Board.code == "GSEB", Chapter.verification_status == "VERIFIED")
        )
        assert after_gseb_ver == 0
        after_gseb_ch = db.scalar(
            select(func.count(Chapter.id))
            .join(BoardSubject, Chapter.board_subject_id == BoardSubject.id)
            .join(Board, BoardSubject.board_id == Board.id)
            .where(Board.code == "GSEB")
        )
        assert after_gseb_ch == before_gseb_ch

        # Verify metadata and natural-key source link (no duplicate tilops101.pdf!)
        tilops_count = db.scalar(
            select(func.count(OfficialSource.id)).where(
                OfficialSource.source_url == "https://ncert.nic.in/pdf/publication/otherpublications/tilops101.pdf"
            )
        )
        assert tilops_count == 1
        ver_ch = db.scalar(select(Chapter).where(Chapter.verification_status == "VERIFIED"))
        assert ver_ch.verified_by == "admin@test.edu"
        assert ver_ch.page_references == "p. 64 (PDF p. 82)"

        # Audit log written
        assert db.scalar(
            select(func.count(CurriculumImportLog.id)).where(
                CurriculumImportLog.pack_name == "sync_cbse_class5_math_magic_pilot"
            )
        ) == 1

        # Apply #2 (idempotency — 0 inserts, 0 updates, 0 conflicts!)
        r2 = sync_mod.sync_verified_cbse_c5_math(
            db, _sample_pilot(), dry_run=False, verifier_label_override="admin@test.edu"
        )
        assert r2.chapters_inserted == 0
        assert r2.chapters_updated == 0
        assert r2.chapters_unchanged == 1
        assert r2.topics_inserted == 0
        assert r2.los_inserted == 0
        assert r2.official_sources_inserted == 0
        assert r2.official_sources_upgraded == 0
        assert r2.lo_skill_links_inserted == 0
        assert db.scalar(select(func.count(Chapter.id)).where(Chapter.verification_status == "VERIFIED")) == 1


def test_real_local_sqlite_extraction_matches_10_10_13():
    sqlite_path = Path(__file__).resolve().parents[1] / "learnlens.db"
    if not sqlite_path.exists():
        pytest.skip("Local developer learnlens.db not present")
    pilot = sync_mod.extract_verified_pilot_from_sqlite(sqlite_path)
    assert len(pilot["chapters"]) == 10
    assert len(pilot["topics"]) == 10
    assert len(pilot["learning_outcomes"]) == 13
    assert len({lo["code"] for lo in pilot["learning_outcomes"]}) == 10
    assert len(pilot["sources"]) == 2
