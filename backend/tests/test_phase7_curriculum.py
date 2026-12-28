"""Phase 7 tests: Batch A (Maths Mela 0533), Batch B (GSEB portals), board-summary, provenance, cross-board isolation."""

from __future__ import annotations

from datetime import datetime, timezone
import sys
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumVersion,
    Grade,
    LearningOutcome,
    OfficialSource,
    Subject,
    Topic,
)
from app.models.user import ROLE_ADMIN, User
from scripts.sync_phase7_batch_ab import MATHS_MELA_VERSION, MATHS_MELA_YEAR, run_sync


def _seed_minimal_cbse_gseb(db):
    now = datetime.now(timezone.utc)
    cbse = Board(code="CBSE", name="Central Board of Secondary Education", board_type="national")
    gseb = Board(code="GSEB", name="Gujarat Secondary and Higher Secondary Education Board", board_type="state", state="Gujarat")
    g5 = Grade(grade_number=5, name="Class 5")
    math = Subject(code="MATH", name="Mathematics", subject_category="core", engine_key="mathematics")
    db.add_all([cbse, gseb, g5, math])
    db.flush()

    # Historical Math-Magic verified curriculum
    mm_src = OfficialSource(
        board_id=cbse.id,
        institution="National Council of Educational Research and Training (NCERT)",
        document_title="Math-Magic Book 5 — Textbook in Mathematics for Class V (Preliminaries & Contents)",
        source_url="https://ncert.nic.in/textbook/pdf/eemh1ps.pdf",
        academic_year="2024-2025",
        grade_range="5",
        subject_code="MATH",
        document_type="textbook",
        sha256_checksum="54262e5460e903bd1bf45882a506f1a5350d29922eacf80df622c815355a088f",
        verification_status="VERIFIED",
        verified_by="test-audit",
        verified_at=now,
    )
    lo_src = OfficialSource(
        board_id=None,
        institution="National Council of Educational Research and Training (NCERT)",
        document_title="Learning Outcomes at the Elementary Stage (tilops101.pdf)",
        source_url="https://ncert.nic.in/pdf/publication/otherpublications/tilops101.pdf",
        academic_year="2017-active",
        grade_range="1-8",
        subject_code="MATH",
        document_type="learning_outcomes",
        sha256_checksum="18024190d8d8a7b0516bf6bcab14dc209f4751b91acb0b0c952e2c27b4ac3317",
        verification_status="VERIFIED",
        verified_by="test-audit",
        verified_at=now,
    )
    db.add_all([mm_src, lo_src])
    db.flush()

    cv_old = CurriculumVersion(
        board_id=cbse.id,
        academic_year="2024-2025",
        version="Math-Magic-LO2017",
        source_institution="NCERT",
        verification_status="VERIFIED",
        verified_at=now,
    )
    cv_gseb = CurriculumVersion(
        board_id=gseb.id,
        academic_year="2026-2027",
        version="1.0",
        source_institution="GCERT",
        verification_status="IN_PROGRESS",
    )
    db.add_all([cv_old, cv_gseb])
    db.flush()

    bs_old = BoardSubject(
        board_id=cbse.id,
        curriculum_version_id=cv_old.id,
        grade_id=g5.id,
        subject_id=math.id,
        availability_status="available",
        coverage_status="VERIFIED",
    )
    bs_gseb = BoardSubject(
        board_id=gseb.id,
        curriculum_version_id=cv_gseb.id,
        grade_id=g5.id,
        subject_id=math.id,
        availability_status="available",
        coverage_status="IMPORTED",
    )
    db.add_all([bs_old, bs_gseb])
    db.flush()

    ch_old = Chapter(
        board_subject_id=bs_old.id,
        chapter_number=4,
        name="Parts and Wholes",
        verification_status="VERIFIED",
        verified_by="test-audit",
        verified_at=now,
        source_document=mm_src.document_title,
        page_references="p. 64 (PDF p. 82)",
        curriculum_version="Math-Magic-LO2017",
        official_source_id=mm_src.id,
    )
    ch_gseb = Chapter(
        board_subject_id=bs_gseb.id,
        chapter_number=1,
        name="The Fish Tale",
        name_local="રાષ્ટ્રીય ફળ - કેરી",
        verification_status="IMPORTED",
    )
    db.add_all([ch_old, ch_gseb])
    db.flush()

    tp_old = Topic(
        chapter_id=ch_old.id,
        name="Fractions & Equivalence",
        verification_status="VERIFIED",
        verified_by="test-audit",
        verified_at=now,
        source_document=lo_src.document_title,
        page_references="p. 64 (PDF p. 82)",
        curriculum_version="Math-Magic-LO2017",
        official_source_id=lo_src.id,
    )
    db.add(tp_old)
    db.flush()

    db.add(
        LearningOutcome(
            topic_id=tp_old.id,
            code="CBSE-NCERT-5M-LO4",
            description="Identifies and forms equivalent fractions of a given fraction.",
            cognitive_level="understanding",
            verification_status="VERIFIED",
            verified_by="test-audit",
            verified_at=now,
            source_document=lo_src.document_title,
            page_references="p. 64 (PDF p. 82)",
            curriculum_version="Math-Magic-LO2017",
            official_source_id=lo_src.id,
        )
    )
    db.commit()
    return {
        "cbse_id": cbse.id,
        "gseb_id": gseb.id,
        "g5_id": g5.id,
        "math_id": math.id,
        "bs_old_id": bs_old.id,
        "ch_old_id": ch_old.id,
        "tp_old_id": tp_old.id,
    }


def _make_admin(db):
    db.add(
        User(
            full_name="Test Admin",
            email="admin-p7@learnlens.test",
            password_hash="argon2-placeholder-not-used-for-login",
            role=ROLE_ADMIN,
            is_active=True,
        )
    )
    db.commit()


def test_sync_idempotency_and_version_coexistence(client: TestClient, db_session_factory):
    with db_session_factory() as db:
        ids = _seed_minimal_cbse_gseb(db)
        _make_admin(db)

        rep_dry = run_sync(db, apply=False)
        assert rep_dry.dry_run is True
        assert rep_dry.conflicts == []
        assert rep_dry.chapters_inserted == 15
        assert rep_dry.sources_inserted == 3
        assert rep_dry.sources_updated == 2  # existing Math-Magic + tilops101 enriched
        assert rep_dry.math_magic_preserved == 1
        assert rep_dry.gseb_imported_preserved == 1

        rep_1 = run_sync(db, apply=True)
        assert rep_1.conflicts == []
        assert rep_1.chapters_inserted == 15
        assert rep_1.topics_inserted == 15

        rep_2 = run_sync(db, apply=True)
        assert rep_2.conflicts == []
        assert rep_2.sources_inserted == 0
        assert rep_2.sources_updated == 0
        assert rep_2.chapters_inserted == 0
        assert rep_2.chapters_updated == 0
        assert rep_2.topics_inserted == 0

    # Board summary endpoint reports honest counts
    r_sum = client.get("/api/v1/curriculum/board-summary")
    assert r_sum.status_code == 200
    by_code = {row["board_code"]: row for row in r_sum.json()}
    assert by_code["CBSE"]["verified_chapters"] == 16  # 1 Math-Magic + 15 Maths Mela
    assert by_code["CBSE"]["verified_source_count"] == 2
    assert by_code["CBSE"]["missing_verified_sources"] is False
    assert by_code["GSEB"]["verified_chapters"] == 0
    assert by_code["GSEB"]["imported_chapters"] == 1
    assert by_code["GSEB"]["missing_verified_sources"] is True

    # Source metadata exposed accurately
    r_src = client.get("/api/v1/curriculum/sources")
    assert r_src.status_code == 200
    mm = next(s for s in r_src.json() if "Maths Mela" in s["document_title"])
    assert mm["publication_year"] == "2025"
    assert mm["curriculum_version"] == MATHS_MELA_VERSION
    assert mm["language"] == "en"
    assert mm["last_checked_at"] is not None
    assert mm["verification_status"] == "VERIFIED"

    gsstb = next(s for s in r_src.json() if "GSSTB Official Textbook Portal" in s["document_title"])
    assert gsstb["verification_status"] == "IN_PROGRESS"
    assert gsstb["board_code"] == "GSEB"

    # Both versions coexist cleanly; academic_year filter isolates Maths Mela
    r_cov_2627 = client.get(
        "/api/v1/curriculum/coverage",
        params={"board_code": "CBSE", "grade_number": 5, "academic_year": MATHS_MELA_YEAR},
    )
    assert r_cov_2627.status_code == 200
    assert len(r_cov_2627.json()) == 1
    assert r_cov_2627.json()[0]["curriculum_version"] == MATHS_MELA_VERSION
    assert r_cov_2627.json()[0]["chapter_count"] == 15

    r_cov_2425 = client.get(
        "/api/v1/curriculum/coverage",
        params={"board_code": "CBSE", "grade_number": 5, "academic_year": "2024-2025"},
    )
    assert r_cov_2425.status_code == 200
    assert len(r_cov_2425.json()) == 1
    assert r_cov_2425.json()[0]["curriculum_version"] == "Math-Magic-LO2017"

    # Chapters list exposes both versions with distinct curriculum_version metadata
    r_ch = client.get(
        f"/api/v1/curriculum/subjects/{ids['math_id']}/chapters",
        params={"board_id": ids["cbse_id"], "grade_id": ids["g5_id"]},
    )
    assert r_ch.status_code == 200
    versions = {c["curriculum_version"] for c in r_ch.json()}
    assert {"Math-Magic-LO2017", MATHS_MELA_VERSION}.issubset(versions)


def test_cross_board_rejection_and_honest_provenance(client: TestClient, db_session_factory):
    with db_session_factory() as db:
        ids = _seed_minimal_cbse_gseb(db)
        _make_admin(db)
        run_sync(db, apply=True)

        mela_cv = db.scalar(select(CurriculumVersion).where(CurriculumVersion.version == MATHS_MELA_VERSION))
        mela_bs = db.scalar(
            select(BoardSubject).where(BoardSubject.curriculum_version_id == mela_cv.id)
        )
        mela_ch_frac = db.scalar(
            select(Chapter).where(Chapter.board_subject_id == mela_bs.id, Chapter.chapter_number == 2)
        )
        mela_tp_frac = db.scalar(select(Topic).where(Topic.chapter_id == mela_ch_frac.id))
        mela_ch_data = db.scalar(
            select(Chapter).where(Chapter.board_subject_id == mela_bs.id, Chapter.chapter_number == 15)
        )
        mela_tp_data = db.scalar(select(Topic).where(Topic.chapter_id == mela_ch_data.id))
        mela_cv_id = mela_cv.id
        mela_ch_frac_id, mela_tp_frac_id = mela_ch_frac.id, mela_tp_frac.id
        mela_ch_data_id, mela_tp_data_id = mela_ch_data.id, mela_tp_data.id

    # Create a Class 5 Math classroom
    cls_res = client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
    )
    assert cls_res.status_code == 201
    class_id = cls_res.json()["id"]

    # Cross-board leakage MUST be rejected (CBSE Maths Mela chapter under GSEB)
    bad = client.post(
        "/api/v1/assessments",
        json={
            "class_id": class_id,
            "title": "Illegal Cross Board",
            "subject": "Mathematics",
            "board_id": ids["gseb_id"],
            "grade_id": ids["g5_id"],
            "subject_id": ids["math_id"],
            "chapter_id": mela_ch_frac_id,
            "selected_skills": ["Fractions"],
            "difficulty": "easy",
            "question_count": 3,
            "question_types": ["mcq_single"],
        },
    )
    assert bad.status_code == 422

    # Maths Mela assessment generates valid MCQs with syllabus_verified=False (topics IN_PROGRESS)
    for label, ch_id, tp_id, skill in [
        ("Fractions", mela_ch_frac_id, mela_tp_frac_id, "Fractions"),
        ("Data", mela_ch_data_id, mela_tp_data_id, "Data Handling"),
    ]:
        a_res = client.post(
            "/api/v1/assessments",
            json={
                "class_id": class_id,
                "title": f"Maths Mela {label}",
                "subject": "Mathematics",
                "board_id": ids["cbse_id"],
                "curriculum_version_id": mela_cv_id,
                "grade_id": ids["g5_id"],
                "subject_id": ids["math_id"],
                "chapter_id": ch_id,
                "topic_id": tp_id,
                "selected_skills": [skill],
                "difficulty": "easy",
                "question_count": 4,
                "question_types": ["mcq_single"],
            },
        )
        assert a_res.status_code == 201, a_res.text
        aid = a_res.json()["id"]
        g_res = client.post(f"/api/v1/assessments/{aid}/generate-questions", json={"replace_existing": True})
        assert g_res.status_code == 200, g_res.text
        qs = g_res.json()["questions"]
        assert len(qs) == 4
        for q in qs:
            assert len(set(q["options"].values())) == 4
            prov = q["provenance"]
            assert prov["academic_year"] == MATHS_MELA_YEAR
            assert prov["curriculum_version"] == MATHS_MELA_VERSION
            assert prov["chapter_verification_status"] == "VERIFIED"
            assert prov["topic_verification_status"] == "IN_PROGRESS"
            assert prov["syllabus_verified"] is False
            assert prov["verified_learning_outcome_codes"] == []

    # Historical Math-Magic assessment keeps syllabus_verified=True
    mm_a = client.post(
        "/api/v1/assessments",
        json={
            "class_id": class_id,
            "title": "Math-Magic Parts and Wholes",
            "subject": "Mathematics",
            "board_id": ids["cbse_id"],
            "grade_id": ids["g5_id"],
            "subject_id": ids["math_id"],
            "chapter_id": ids["ch_old_id"],
            "topic_id": ids["tp_old_id"],
            "selected_skills": ["Fractions"],
            "difficulty": "easy",
            "question_count": 2,
            "question_types": ["mcq_single"],
        },
    )
    assert mm_a.status_code == 201, mm_a.text
    mm_g = client.post(
        f"/api/v1/assessments/{mm_a.json()['id']}/generate-questions",
        json={"replace_existing": True},
    )
    assert mm_g.status_code == 200, mm_g.text
    for q in mm_g.json()["questions"]:
        assert q["provenance"]["syllabus_verified"] is True
        assert q["provenance"]["curriculum_version"] == "Math-Magic-LO2017"
        assert "CBSE-NCERT-5M-LO4" in q["provenance"]["verified_learning_outcome_codes"]
