"""Tests for deterministic recommendations, teaching plans, worksheet integration, PDFs & RBAC."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.models.curriculum import Board, BoardSubject, Chapter, CurriculumVersion, Grade, Subject, Topic
from app.models.omr_scan import OmrScan
from app.models.worksheet_issuance import WorksheetIssuance
from sqlalchemy import select


def _seed_rec_scenario(client: TestClient, db_session_factory):
    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "TP", "academic_year": "2026-2027"},
    ).json()
    s1 = client.post(f"/api/v1/classes/{cls['id']}/students", json={"name": "Aarav", "roll_number": "01"}).json()
    s2 = client.post(f"/api/v1/classes/{cls['id']}/students", json={"name": "Diya", "roll_number": "02"}).json()
    s3 = client.post(f"/api/v1/classes/{cls['id']}/students", json={"name": "Kabir", "roll_number": "03"}).json()

    # Create 3 assessments: Fractions (2x -> >=5 responses), Geometry (1x -> small sample <5)
    asms = []
    q_lists = []
    for idx, (title, topic_name) in enumerate([
        ("Quiz 1 Fractions", "Fractions"),
        ("Quiz 2 Fractions", "Fractions"),
        ("Quiz 3 Geometry", "Geometry"),
    ], start=1):
        asm = client.post(
            "/api/v1/assessments",
            json={
                "class_id": cls["id"], "title": title, "subject": "Mathematics",
                "topic": topic_name, "selected_skills": [topic_name],
                "difficulty": "easy", "question_count": 4, "question_types": ["mcq_single"],
            },
        ).json()
        qs = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 20 + idx}).json()["questions"]
        client.post(f"/api/v1/assessments/{asm['id']}/validate")
        client.post(f"/api/v1/assessments/{asm['id']}/approve")
        client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue")
        asms.append(asm)
        q_lists.append(qs)

    db = db_session_factory()
    try:
        def add_scan(asm_idx, stu, correct_n, status="confirmed", days_ago=1, tag="t"):
            asm = asms[asm_idx]
            qs = q_lists[asm_idx]
            iss = db.scalar(select(WorksheetIssuance).where(
                WorksheetIssuance.assessment_id == asm["id"],
                WorksheetIssuance.student_id == stu["id"],
            ))
            qres = []
            for i, q in enumerate(qs):
                ok = i < correct_n
                qres.append({
                    "question_id": q["id"], "question_order": q["question_order"], "skill": q["skill"],
                    "final_option": q["correct_option"] if ok else next(k for k in ("A", "B", "C", "D") if k != q["correct_option"]),
                    "correct_option": q["correct_option"],
                    "outcome": "correct" if ok else "incorrect",
                    "marks_awarded": 1 if ok else 0,
                })
            max_m = len(qs)
            ts = datetime.now(timezone.utc) - timedelta(days=days_ago)
            db.add(OmrScan(
                issuance_id=iss.id, assessment_id=asm["id"], student_id=stu["id"],
                image_sha256=f"{tag}_{asm_idx}_{stu['id']}"[:64].ljust(64, "0"),
                status=status, alignment_status="aligned", quality_metrics={}, detections=[],
                evaluation={
                    "eligible_mcq_count": max_m, "skipped_non_mcq_count": 0,
                    "correct_count": correct_n, "incorrect_count": max_m - correct_n,
                    "blank_count": 0, "review_pending_count": 0 if status == "confirmed" else 1,
                    "total_marks": correct_n, "max_marks": max_m,
                    "percentage": round((correct_n / max_m) * 100.0, 1),
                    "question_results": qres,
                },
                review_required_count=0 if status == "confirmed" else 1,
                confirmed_at=ts if status == "confirmed" else None, created_at=ts, updated_at=ts,
            ))

        # Fractions: 16 responses total: 7 correct => 43.8% (<50% -> topic_revision!)
        # Diya: 25% -> 25% (individual_support + part of small_group)
        # Kabir: 50% -> 25% (individual_support + decline -25pp -> foundational_revision!)
        # Aarav: 50% -> 100% (improving +50pp -> difficulty_adjustment!)
        add_scan(0, s1, 2, days_ago=14, tag="a0")
        add_scan(1, s1, 3, days_ago=5, tag="a1")
        add_scan(0, s2, 1, days_ago=14, tag="d0")
        add_scan(1, s2, 1, days_ago=5, tag="d1")
        add_scan(0, s3, 2, days_ago=14, tag="k0")
        add_scan(1, s3, 1, days_ago=5, tag="k1")
        # Wait: total correct in Fractions = 2+4+1+1+2+1 = 11 / 24 = 45.8% (<50%!)
        # Geometry: only 4 responses (Aarav confirmed), Diya needs_review EXCLUDED -> insufficient_data!
        add_scan(2, s1, 4, days_ago=2, tag="a2")
        add_scan(2, s2, 0, status="needs_review", days_ago=1, tag="d2")
        db.commit()
    finally:
        db.close()
    return cls, (s1, s2, s3), asms


def test_recommendations_rules_sample_size_and_unconfirmed_exclusion(client: TestClient, db_session_factory) -> None:
    cls, (s1, s2, s3), _ = _seed_rec_scenario(client, db_session_factory)
    res = client.get(f"/api/v1/teaching-plans/recommendations?class_id={cls['id']}").json()
    assert res["confirmed_evaluations_used"] == 7
    assert res["pending_scans_excluded"] == 1
    assert res["insufficient_data_note"] is not None

    cats = {(r["category"], r["topic_name"]) for r in res["recommendations"]}
    assert ("topic_revision", "Fractions") in cats
    assert ("further_assessment", "Geometry") in cats
    assert ("small_group_activity", "Fractions") in cats

    by_key = {r["category"]: r for r in res["recommendations"]}
    assert by_key["further_assessment"]["confidence"] == "insufficient_data"
    assert by_key["topic_revision"]["priority"] == "high"
    assert by_key["difficulty_adjustment"]["relevant_students"] == [f"{s1['name']} (Roll 01)"]
    assert by_key["foundational_revision"]["relevant_students"] == [f"{s3['name']} (Roll 03)"]

    # Create a plan from a recommendation & verify status updates to 'planned'
    top_rec = by_key["topic_revision"]
    plan_res = client.post(
        "/api/v1/teaching-plans",
        json={
            "class_id": cls["id"],
            "topic_name": top_rec["topic_name"],
            "language": "en",
            "mode": "group",
            "difficulty": "easy",
            "duration_minutes": 40,
            "practice_question_count": 5,
            "recommendation_key": top_rec["recommendation_key"],
            "learning_gap_override": top_rec["reason"],
        },
    )
    assert plan_res.status_code == 201, plan_res.text
    plan = plan_res.json()
    assert plan["syllabus_verified"] is False
    assert len(plan["items"]) == 5

    res2 = client.get(f"/api/v1/teaching-plans/recommendations?class_id={cls['id']}").json()
    linked = next(r for r in res2["recommendations"] if r["recommendation_key"] == top_rec["recommendation_key"])
    assert linked["status"] == "planned" and linked["linked_plan_id"] == plan["id"]


def test_teaching_plan_crud_worksheet_gen_and_multilingual_pdfs(client: TestClient) -> None:
    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "B", "academic_year": "2026-2027"},
    ).json()

    for lang, expected_marker in (("en", b"NotoSans"), ("hi", b"NotoSansDevanagari"), ("gu", b"NotoSansGujarati")):
        p = client.post(
            "/api/v1/teaching-plans",
            json={
                "class_id": cls["id"],
                "topic_name": "Fractions" if lang == "en" else ("भिन्न" if lang == "hi" else "અપૂર્ણાંક"),
                "language": lang,
                "mode": "individual" if lang == "gu" else "group",
                "difficulty": "easy",
                "duration_minutes": 35,
                "practice_question_count": 4,
            },
        )
        assert p.status_code == 201, p.text
        plan = p.json()

        # Generate linked practice worksheet via REAL local Python engine + validator!
        if lang == "en":
            gen = client.post(
                f"/api/v1/teaching-plans/{plan['id']}/generate-worksheet",
                json={"seed": 7, "question_count": 4},
            )
            assert gen.status_code == 200, gen.text
            gbody = gen.json()
            assert gbody["generated_count"] == 4
            assert gbody["is_valid"] is True
            assert gbody["syllabus_verified"] is False

            # Edit & complete
            upd = client.patch(
                f"/api/v1/teaching-plans/{plan['id']}",
                json={"status": "completed", "teacher_notes": "Students completed revision smoothly."},
            )
            assert upd.status_code == 200 and upd.json()["status"] == "completed"
            assert upd.json()["completed_at"] is not None

        pdf = client.get(f"/api/v1/teaching-plans/{plan['id']}/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        assert expected_marker in pdf.content


def test_verified_curriculum_plan_flag_and_ownership_idor(test_settings, db_session_factory) -> None:
    from app.core.config import get_settings
    from app.db.session import get_db
    from app.main import create_app

    app = create_app(test_settings)
    def override_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: test_settings

    # Seed verified Chapter + Topic in test DB
    db = db_session_factory()
    try:
        b = Board(id="b1", code="CBSE", name="CBSE", board_type="national", country="India")
        g = Grade(id="g5", grade_number=5, name="Class 5")
        s = Subject(id="s_math", code="MATH", name="Mathematics", subject_category="core", engine_key="mathematics")
        cv = CurriculumVersion(id="cv1", board_id="b1", academic_year="2024-2025", version="v1", source_institution="NCERT")
        bs = BoardSubject(id="bs1", board_id="b1", curriculum_version_id="cv1", grade_id="g5", subject_id="s_math")
        ch = Chapter(id="ch_ver", board_subject_id="bs1", chapter_number=4, name="Parts and Wholes", verification_status="VERIFIED")
        tp = Topic(id="tp_ver", chapter_id="ch_ver", name="Fractions & Equivalence", verification_status="VERIFIED")
        db.add_all([b, g, s, cv, bs, ch, tp])
        db.commit()
    finally:
        db.close()

    t1 = TestClient(app)
    t2 = TestClient(app)
    r1 = t1.post("/api/v1/auth/register", json={"full_name": "Teacher One", "email": "tp-t1@learnlens.invalid", "password": "Password!123"})
    r2 = t2.post("/api/v1/auth/register", json={"full_name": "Teacher Two", "email": "tp-t2@learnlens.invalid", "password": "Password!123"})
    t1.headers["X-CSRF-Token"] = r1.json()["csrf_token"]
    t2.headers["X-CSRF-Token"] = r2.json()["csrf_token"]

    cls = t1.post("/api/v1/classes", json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"}).json()
    plan = t1.post("/api/v1/teaching-plans", json={
        "class_id": cls["id"], "chapter_id": "ch_ver", "topic_id": "tp_ver", "topic_name": "Fractions & Equivalence",
    }).json()
    assert plan["syllabus_verified"] is True

    # Teacher 2 cannot access, edit, generate worksheet, export PDF, or delete Teacher 1's plan!
    assert t2.get("/api/v1/teaching-plans").json() == []
    assert t2.get(f"/api/v1/teaching-plans/{plan['id']}").status_code == 403
    assert t2.patch(f"/api/v1/teaching-plans/{plan['id']}", json={"title": "Hacked"}).status_code == 403
    assert t2.post(f"/api/v1/teaching-plans/{plan['id']}/generate-worksheet").status_code == 403
    assert t2.get(f"/api/v1/teaching-plans/{plan['id']}/pdf").status_code == 403
    assert t2.delete(f"/api/v1/teaching-plans/{plan['id']}").status_code == 403
