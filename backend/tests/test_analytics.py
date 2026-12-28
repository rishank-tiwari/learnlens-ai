"""Comprehensive tests for Learning Analytics, Student Progress, Indicators, Security & PDF reports."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.models.omr_scan import OmrScan


def _seed_analytics_scenario(client: TestClient, db_session_factory):
    """Create 1 class, 3 students, 3 assessments, and realistic confirmed + unconfirmed OMR scans."""
    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Class 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
    ).json()
    s1 = client.post(f"/api/v1/classes/{cls['id']}/students", json={"name": "Aarav (आराव / આરવ)", "roll_number": "01"}).json()
    s2 = client.post(f"/api/v1/classes/{cls['id']}/students", json={"name": "Diya (दीया / દિયા)", "roll_number": "02"}).json()
    s3 = client.post(f"/api/v1/classes/{cls['id']}/students", json={"name": "Kabir (कबीर / કબીર)", "roll_number": "03"}).json()

    asms = []
    q_lists = []
    for idx, (title, topic_name) in enumerate([
        ("Math Quiz 1 — Fractions (भिन्न / અપૂર્ણાંક)", "Fractions"),
        ("Math Quiz 2 — Fractions Practice", "Fractions"),
        ("Math Quiz 3 — Geometry Basics", "Geometry"),
    ], start=1):
        asm = client.post(
            "/api/v1/assessments",
            json={
                "class_id": cls["id"],
                "title": title,
                "subject": "Mathematics",
                "topic": topic_name,
                "selected_skills": [topic_name],
                "difficulty": "easy",
                "question_count": 4,
                "question_types": ["mcq_single"],
            },
        ).json()
        qs = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 10 + idx}).json()["questions"]
        assert client.post(f"/api/v1/assessments/{asm['id']}/validate").json()["is_valid"]
        assert client.post(f"/api/v1/assessments/{asm['id']}/approve").status_code == 200
        client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue")
        asms.append(asm)
        q_lists.append(qs)

    db = db_session_factory()
    try:
        from app.models.worksheet_issuance import WorksheetIssuance
        from sqlalchemy import select

        def add_scan(asm_idx, stu, outcomes, status="confirmed", days_ago=1, skipped_non_mcq=0, sha_tag="x"):
            asm = asms[asm_idx]
            qs = q_lists[asm_idx]
            iss = db.scalar(select(WorksheetIssuance).where(
                WorksheetIssuance.assessment_id == asm["id"],
                WorksheetIssuance.student_id == stu["id"],
            ))
            qres = []
            corr = inc = blk = 0
            for q, oc in zip(qs, outcomes):
                if oc == "correct":
                    corr += 1
                    fopt = q["correct_option"]
                    marks = 1
                elif oc == "incorrect":
                    inc += 1
                    fopt = next(k for k in ("A", "B", "C", "D") if k != q["correct_option"])
                    marks = 0
                else:
                    blk += 1
                    fopt = None
                    marks = 0
                qres.append({
                    "question_id": q["id"],
                    "question_order": q["question_order"],
                    "skill": q["skill"],
                    "final_option": fopt,
                    "correct_option": q["correct_option"],
                    "outcome": oc,
                    "marks_awarded": marks,
                })
            max_m = len(qs)
            pct = round((corr / max_m) * 100.0, 1)
            ts = datetime.now(timezone.utc) - timedelta(days=days_ago)
            scan = OmrScan(
                issuance_id=iss.id,
                assessment_id=asm["id"],
                student_id=stu["id"],
                image_sha256=f"{sha_tag}_{asm_idx}_{stu['id']}"[:64].ljust(64, "0"),
                status=status,
                alignment_status="aligned",
                quality_metrics={},
                detections=[],
                evaluation={
                    "eligible_mcq_count": max_m,
                    "skipped_non_mcq_count": skipped_non_mcq,
                    "correct_count": corr,
                    "incorrect_count": inc,
                    "blank_count": blk,
                    "review_pending_count": 0 if status == "confirmed" else 1,
                    "total_marks": corr,
                    "max_marks": max_m,
                    "percentage": pct,
                    "question_results": qres,
                },
                review_required_count=0 if status == "confirmed" else 1,
                confirmed_at=ts if status == "confirmed" else None,
                created_at=ts,
                updated_at=ts,
            )
            db.add(scan)

        # Student 1 (Aarav): 100% -> 50% (significant decline of -50pp!) + 100% in Geometry
        add_scan(0, s1, ["correct", "correct", "correct", "correct"], days_ago=14, skipped_non_mcq=1, sha_tag="a1")
        add_scan(1, s1, ["correct", "correct", "incorrect", "blank"], days_ago=7, sha_tag="a2")
        add_scan(2, s1, ["correct", "correct", "correct", "correct"], days_ago=2, sha_tag="a3")
        # Student 2 (Diya): 25% -> 25% (repeated low score + drives Fractions topic low accuracy!)
        add_scan(0, s2, ["correct", "incorrect", "incorrect", "incorrect"], days_ago=14, sha_tag="d1")
        add_scan(1, s2, ["incorrect", "correct", "incorrect", "blank"], days_ago=7, sha_tag="d2")
        # Unconfirmed scan for Diya on Quiz 3 — MUST NOT count in finalized metrics!
        add_scan(2, s2, ["correct", "correct", "correct", "correct"], status="needs_review", days_ago=1, sha_tag="d3")
        # Student 3 (Kabir): 0 confirmed scans -> triggers missed_assessments (>=2)!
        db.commit()
    finally:
        db.close()

    return cls, (s1, s2, s3), asms


def test_analytics_aggregation_excludes_unconfirmed_and_skipped_non_mcq(client: TestClient, db_session_factory) -> None:
    cls, (s1, s2, s3), asms = _seed_analytics_scenario(client, db_session_factory)

    ov = client.get("/api/v1/analytics/overview").json()
    assert ov["total_classes"] == 1
    assert ov["total_students"] == 3
    assert ov["participating_students"] == 2
    assert ov["confirmed_evaluations"] == 5  # Diya's needs_review scan MUST be excluded!
    assert ov["pending_scans"] == 1
    # Average of [100, 50, 100, 25, 25] = 300 / 5 = 60.0%
    assert ov["average_pct"] == 60.0
    assert ov["highest_pct"] == 100.0
    assert ov["lowest_pct"] == 25.0
    # Skipped non-MCQ must NOT inflate incorrect_count!
    rd = ov["response_distribution"]
    assert rd["skipped_non_mcq_count"] == 1
    assert rd["total_evaluated_mcqs"] == 20  # 5 confirmed * 4 MCQs
    assert rd["correct_count"] == 12
    assert rd["incorrect_count"] == 6
    assert rd["blank_count"] == 2

    # Topic aggregation: Fractions has 16 responses (>=5 -> sufficient_sample=True, acc=50.0%)
    # Geometry has 4 responses (<5 -> sufficient_sample=False!)
    topics = {t["topic_name"]: t for t in ov["topic_performance"]}
    assert topics["Fractions"]["sufficient_sample"] is True
    assert topics["Fractions"]["evaluated_responses"] == 16
    assert topics["Fractions"]["accuracy_pct"] == 50.0
    assert topics["Fractions"]["syllabus_verified"] is False
    assert topics["Geometry"]["sufficient_sample"] is False
    assert topics["Geometry"]["evaluated_responses"] == 4

    # Explainable indicators
    codes = {(i["rule_code"], i["entity_id"]) for i in ov["indicators"]}
    assert ("repeated_low_score", s2["id"]) in codes
    assert ("missed_assessments", s3["id"]) in codes

    # Acknowledge indicator persists!
    low_ind = next(i for i in ov["indicators"] if i["rule_code"] == "repeated_low_score")
    ack = client.post(
        f"/api/v1/analytics/indicators/{low_ind['indicator_key']}/state",
        json={"status": "acknowledged", "notes": "Discussing with student next class."},
    )
    assert ack.status_code == 200 and ack.json()["status"] == "acknowledged"
    ov2 = client.get("/api/v1/analytics/overview").json()
    same_ind = next(i for i in ov2["indicators"] if i["indicator_key"] == low_ind["indicator_key"])
    assert same_ind["status"] == "acknowledged"


def test_student_progress_date_filter_and_multilingual_pdfs(client: TestClient, db_session_factory) -> None:
    cls, (s1, s2, _), asms = _seed_analytics_scenario(client, db_session_factory)

    # Student progress (Aarav: 3 confirmed evaluations, avg = 83.3%)
    sp = client.get(f"/api/v1/analytics/students/{s1['id']}").json()
    assert sp["confirmed_assessments"] == 3
    assert sp["average_pct"] == 83.3
    assert len(sp["history"]) == 3
    assert sp["history"][0]["comparable_group"] == "Class 5 • Mathematics"

    # Date filter: only last 10 days -> excludes day-14 Quiz 1!
    start_d = (datetime.now(timezone.utc) - timedelta(days=10)).date().isoformat()
    ov_filtered = client.get(f"/api/v1/analytics/overview?start_date={start_d}").json()
    assert ov_filtered["confirmed_evaluations"] == 3  # Quiz 2 (s1, s2) + Quiz 3 (s1)

    # Invalid date range -> 422
    bad_dates = client.get("/api/v1/analytics/overview?start_date=2026-12-30&end_date=2026-12-01")
    assert bad_dates.status_code == 422

    # Assessment analysis
    aa = client.get(f"/api/v1/analytics/assessments/{asms[0]['id']}").json()
    assert aa["confirmed_evaluations"] == 2
    assert aa["average_pct"] == 62.5
    assert len(aa["question_performance"]) == 4

    # Class topics endpoint
    ct = client.get(f"/api/v1/analytics/topics/{cls['id']}").json()
    assert any(t["topic_name"] == "Fractions" for t in ct)

    # All 3 multilingual PDF reports generate cleanly with embedded Noto Indic fonts
    for url in (
        f"/api/v1/analytics/students/{s1['id']}/report/pdf",
        f"/api/v1/analytics/classes/{cls['id']}/report/pdf",
        f"/api/v1/analytics/assessments/{asms[0]['id']}/report/pdf",
    ):
        r = client.get(url)
        assert r.status_code == 200 and r.content.startswith(b"%PDF")
        assert b"NotoSansDevanagari" in r.content and b"NotoSansGujarati" in r.content


def test_analytics_ownership_isolation_idor(test_settings, db_session_factory) -> None:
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

    t1 = TestClient(app)
    t2 = TestClient(app)
    r1 = t1.post("/api/v1/auth/register", json={"full_name": "Teacher One", "email": "an-t1@learnlens.invalid", "password": "Password!123"})
    r2 = t2.post("/api/v1/auth/register", json={"full_name": "Teacher Two", "email": "an-t2@learnlens.invalid", "password": "Password!123"})
    t1.headers["X-CSRF-Token"] = r1.json()["csrf_token"]
    t2.headers["X-CSRF-Token"] = r2.json()["csrf_token"]

    cls, (s1, _, _), asms = _seed_analytics_scenario(t1, db_session_factory)

    # Teacher 2 sees zero data in overview and gets 403 on every Teacher 1 analytics endpoint & PDF!
    ov2 = t2.get("/api/v1/analytics/overview").json()
    assert ov2["total_classes"] == 0 and ov2["confirmed_evaluations"] == 0
    for path in (
        f"/api/v1/analytics/classes/{cls['id']}",
        f"/api/v1/analytics/students/{s1['id']}",
        f"/api/v1/analytics/assessments/{asms[0]['id']}",
        f"/api/v1/analytics/topics/{cls['id']}",
        f"/api/v1/analytics/classes/{cls['id']}/report/pdf",
        f"/api/v1/analytics/students/{s1['id']}/report/pdf",
        f"/api/v1/analytics/assessments/{asms[0]['id']}/report/pdf",
    ):
        assert t2.get(path).status_code == 403, f"IDOR leak on {path}"
