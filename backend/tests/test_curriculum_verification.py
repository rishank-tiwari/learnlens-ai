"""Quality tests for official source registry, verification workflow, and cross-board isolation."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.db.session import SessionLocal
from app.services.curriculum_extraction_service import extract_learning_outcomes_from_pdf
from app.services.curriculum_verification_service import seed_official_sources
from app.services.generator.base import GenerationConfig
from app.services.generator.orchestrator import QuestionGenerationOrchestrator


def _seed_registry(client: TestClient) -> dict[str, dict]:
    seed_path = (
        Path(__file__).resolve().parent.parent
        / "app"
        / "data"
        / "curriculum_packs"
        / "registry_seed.json"
    )
    pack = json.loads(seed_path.read_text(encoding="utf-8"))
    resp = client.post("/api/v1/admin/curriculum/import", json={"source_format": "json", "pack": pack})
    assert resp.status_code == 200
    boards = client.get("/api/v1/curriculum/boards").json()
    return {b["code"]: b for b in boards}


def test_import_never_auto_verifies_and_requires_evidence_for_verified(client: TestClient) -> None:
    boards = _seed_registry(client)
    # Try importing a pack claiming VERIFIED — must be downgraded to IMPORTED!
    sneaky_pack = {
        "pack_name": "sneaky_auto_verify",
        "chapters_seed": [
            {
                "subject_code": "MATH",
                "grades": [5],
                "chapter_number": 77,
                "name": "Test Chapter",
                "topics": ["Test Topic"],
                "skills": ["Test Skill"],
                "boards": ["CBSE"],
                "verification_status": "VERIFIED",
            }
        ],
    }
    resp = client.post("/api/v1/admin/curriculum/import", json={"source_format": "json", "pack": sneaky_pack})
    assert resp.status_code == 200

    cbse = boards["CBSE"]
    g5 = next(g for g in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades").json() if g["grade_number"] == 5)
    math_sub = next(s for s in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades/{g5['id']}/subjects").json() if s["code"] == "MATH")
    chapters = client.get(
        f"/api/v1/curriculum/subjects/{math_sub['subject_id']}/chapters",
        params={"board_id": cbse["id"], "grade_id": g5["id"]},
    ).json()
    ch77 = next(c for c in chapters if c["chapter_number"] == 77)
    assert ch77["verification_status"] == "IMPORTED"

    # Attempting to set VERIFIED through generic status endpoint must fail
    bad_status = client.patch(
        "/api/v1/admin/curriculum/status",
        json={"entity_type": "chapter", "entity_id": ch77["id"], "verification_status": "VERIFIED"},
    )
    assert bad_status.status_code == 422

    # Missing evidence fields must fail with 422
    bad_verify = client.post(
        f"/api/v1/admin/curriculum/chapters/{ch77['id']}/verify",
        json={"verified_by": "Reviewer", "page_references": "", "curriculum_version": "v1"},
    )
    assert bad_verify.status_code == 422

    # With complete authoritative evidence, verification succeeds and tracks metadata
    ok_verify = client.post(
        f"/api/v1/admin/curriculum/chapters/{ch77['id']}/verify",
        json={
            "verified_by": "QA Reviewer",
            "source_document": "NCERT Learning Outcomes at the Elementary Stage (tilops101.pdf)",
            "page_references": "p. 64 (PDF p. 82)",
            "curriculum_version": "NCERT-LO-2017",
        },
    )
    assert ok_verify.status_code == 200
    body = ok_verify.json()
    assert body["verification_status"] == "VERIFIED"
    assert body["verified_by"] == "QA Reviewer"
    assert body["page_references"] == "p. 64 (PDF p. 82)"

    # Marking OUTDATED works cleanly
    outdated = client.patch(
        "/api/v1/admin/curriculum/status",
        json={"entity_type": "chapter", "entity_id": ch77["id"], "verification_status": "OUTDATED", "reviewer": "QA Reviewer"},
    )
    assert outdated.status_code == 200
    assert outdated.json()["verification_status"] == "OUTDATED"


def test_cross_board_leakage_strictly_rejected(client: TestClient) -> None:
    boards = _seed_registry(client)
    cbse = boards["CBSE"]
    gseb = boards["GSEB"]
    g5_cbse = next(g for g in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades").json() if g["grade_number"] == 5)
    g5_gseb = next(g for g in client.get(f"/api/v1/curriculum/boards/{gseb['id']}/grades").json() if g["grade_number"] == 5)
    math_cbse = next(s for s in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades/{g5_cbse['id']}/subjects").json() if s["code"] == "MATH")
    cbse_ch = client.get(
        f"/api/v1/curriculum/subjects/{math_cbse['subject_id']}/chapters",
        params={"board_id": cbse["id"], "grade_id": g5_cbse["id"]},
    ).json()[0]

    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Grade 5", "subject": "Mathematics", "section": "A", "academic_year": "2026-2027"},
    ).json()

    # Cross-board attempt: GSEB board + CBSE chapter MUST fail with 422!
    bad = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": "Cross Board Test",
            "subject": "Mathematics",
            "selected_skills": ["Arithmetic fluency"],
            "board_id": gseb["id"],
            "grade_id": g5_gseb["id"],
            "subject_id": math_cbse["subject_id"],
            "chapter_id": cbse_ch["id"],
        },
    )
    assert bad.status_code == 422
    assert "cross-board" in bad.json()["detail"].lower()

    # Valid same-board CBSE mapping succeeds
    good = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": "Aligned CBSE Test",
            "subject": "Mathematics",
            "selected_skills": ["Arithmetic fluency"],
            "board_id": cbse["id"],
            "grade_id": g5_cbse["id"],
            "subject_id": math_cbse["subject_id"],
            "chapter_id": cbse_ch["id"],
        },
    )
    assert good.status_code == 201


def test_extraction_queue_human_review_and_breakdown(client: TestClient) -> None:
    _seed_registry(client)
    csv_text = (
        "chapter_number,chapter_name,topic_name,learning_outcome_code,learning_outcome_text,skill_name,page_references\n"
        "4,Parts and Wholes,Fractions,NCERT-5M-LO4,Identifies and forms equivalent fractions,Fractions & decimals,p. 64\n"
    )
    st = client.post(
        "/api/v1/admin/curriculum/extractions/stage",
        json={
            "source_format": "csv",
            "content_text": csv_text,
            "board_code": "CBSE",
            "grade_number": 5,
            "subject_code": "MATH",
            "source_document": "ncert_tilops101_learning_outcomes.pdf",
        },
    )
    assert st.status_code == 200
    assert st.json()["review_status"] == "pending_review"

    queue = client.get("/api/v1/admin/curriculum/extractions", params={"review_status": "pending_review"}).json()
    assert len(queue) == 1
    assert queue[0]["needs_human_review"] is True

    bd_before = client.get("/api/v1/curriculum/verification-breakdown", params={"board_code": "CBSE", "grade_number": 5}).json()
    assert bd_before["pending_human_reviews"] == 1
    assert bd_before["learning_outcomes"]["VERIFIED"] == 0

    rev = client.post(
        f"/api/v1/admin/curriculum/extractions/{queue[0]['id']}/review",
        json={"decision": "approved", "reviewed_by": "Pilot Reviewer"},
    )
    assert rev.status_code == 200
    assert rev.json()["review_status"] == "approved"


def test_math_engine_skill_alignment_for_class_5() -> None:
    orch = QuestionGenerationOrchestrator()
    # 1. Arithmetic fluency produces arithmetic (+ or -), NOT fractions
    arith_items, _ = orch.generate(GenerationConfig(
        subject="Mathematics", subject_code="MATH", engine_key="mathematics",
        grade_number=5, skills=["Arithmetic fluency"], difficulty="medium",
        question_count=5, question_types=["mcq_single"], seed=505,
    ))
    assert all("Compute:" in q.question_text for q in arith_items)

    # 2. Class 5 Probability & statistics produces mean/average, NOT probability
    stat_items, _ = orch.generate(GenerationConfig(
        subject="Mathematics", subject_code="MATH", engine_key="mathematics",
        grade_number=5, skills=["Probability & statistics"], difficulty="medium",
        question_count=3, question_types=["mcq_single"], seed=505,
    ))
    assert all("mean" in q.question_text.lower() for q in stat_items)

    # 3. Fraction subtraction never produces trivial 0
    frac_items, _ = orch.generate(GenerationConfig(
        subject="Mathematics", subject_code="MATH", engine_key="mathematics",
        grade_number=5, skills=["Fractions & decimals"], difficulty="medium",
        question_count=10, question_types=["numerical"], seed=505,
    ))
    assert all(q.answer_data.get("expected_answer") != "0" for q in frac_items)


def test_official_ncert_pdf_extraction_finds_class_v_outcomes() -> None:
    pdf = (
        Path(__file__).resolve().parent.parent
        / "app"
        / "data"
        / "official_docs"
        / "ncert_tilops101_learning_outcomes.pdf"
    )
    if not pdf.exists():
        return
    hits = extract_learning_outcomes_from_pdf(pdf, keyword_filter="Class V (Mathematics)", max_pages=90)
    assert any(h["page"] == 82 for h in hits)


def test_topic_verification_workflow_evidence_and_provenance(client: TestClient) -> None:
    boards = _seed_registry(client)
    cbse = boards["CBSE"]
    g5 = next(g for g in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades").json() if g["grade_number"] == 5)
    math_sub = next(s for s in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades/{g5['id']}/subjects").json() if s["code"] == "MATH")
    ch = client.get(
        f"/api/v1/curriculum/subjects/{math_sub['subject_id']}/chapters",
        params={"board_id": cbse["id"], "grade_id": g5["id"]},
    ).json()[0]
    topic = client.get(f"/api/v1/curriculum/chapters/{ch['id']}/topics").json()[0]
    assert topic["verification_status"] == "IMPORTED"

    # Generic status PATCH cannot promote an unverified topic to VERIFIED
    blocked = client.patch(
        "/api/v1/admin/curriculum/status",
        json={"entity_type": "topic", "entity_id": topic["id"], "verification_status": "VERIFIED"},
    )
    assert blocked.status_code == 422

    # Missing page_references must fail
    no_pages = client.post(
        f"/api/v1/admin/curriculum/topics/{topic['id']}/verify",
        json={
            "verified_by": "QA Reviewer",
            "source_document": "Math-Magic Book 5",
            "page_references": "   ",
            "curriculum_version": "CBSE-NCERT-Class5-Math-Magic-2024-25+LO2017",
        },
    )
    assert no_pages.status_code == 422

    # Unknown official_source_id must fail
    bad_src = client.post(
        f"/api/v1/admin/curriculum/topics/{topic['id']}/verify",
        json={
            "verified_by": "QA Reviewer",
            "official_source_id": "src-does-not-exist",
            "page_references": "pp. 1-15 (TOC PDF p. 6)",
            "curriculum_version": "CBSE-NCERT-Class5-Math-Magic-2024-25+LO2017",
        },
    )
    assert bad_src.status_code == 422

    # Valid evidence promotes topic to VERIFIED
    ok = client.post(
        f"/api/v1/admin/curriculum/topics/{topic['id']}/verify",
        json={
            "verified_by": "QA Reviewer",
            "source_document": "NCERT Math-Magic Book 5 (eemh1ps.pdf)",
            "page_references": "pp. 1-15 (TOC PDF p. 6)",
            "curriculum_version": "CBSE-NCERT-Class5-Math-Magic-2024-25+LO2017",
        },
    )
    assert ok.status_code == 200
    assert ok.json()["verification_status"] == "VERIFIED"

    # Question generated against verified topic carries provenance evidence
    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Grade 5", "subject": "Mathematics", "section": "T", "academic_year": "2026-2027"},
    ).json()
    asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": "Topic Provenance Check",
            "subject": "Mathematics",
            "selected_skills": ["Arithmetic fluency"],
            "question_count": 2,
            "board_id": cbse["id"],
            "grade_id": g5["id"],
            "subject_id": math_sub["subject_id"],
            "chapter_id": ch["id"],
            "topic_id": topic["id"],
        },
    ).json()
    gen = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 313})
    assert gen.status_code == 200, gen.text
    prov = gen.json()["questions"][0]["provenance"]
    assert prov["topic_verification_status"] == "VERIFIED"
    assert prov["page_references"] == "pp. 1-15 (TOC PDF p. 6)"


def test_class5_angle_classification_and_measurement_suitability() -> None:
    orch = QuestionGenerationOrchestrator()
    geom, _ = orch.generate(GenerationConfig(
        subject="Mathematics", subject_code="MATH", engine_key="mathematics",
        grade_number=5, skills=["Angles & classification"], difficulty="medium",
        question_count=3, question_types=["mcq_single"], seed=42,
    ))
    assert all("type of angle" in q.question_text.lower() for q in geom)
    assert all(q.options[q.correct_option] in {"Acute angle", "Right angle", "Obtuse angle"} for q in geom)

    meas, _ = orch.generate(GenerationConfig(
        subject="Mathematics", subject_code="MATH", engine_key="mathematics",
        grade_number=5, skills=["Unit conversion measurement"], difficulty="medium",
        question_count=3, question_types=["mcq_single"], seed=42,
    ))
    assert all("convert" in q.question_text.lower() for q in meas)


def test_official_ncert_textbook_tocs_when_present() -> None:
    docs = Path(__file__).resolve().parent.parent / "app" / "data" / "official_docs"
    mela = docs / "ncert_eemm1ps_maths_mela.pdf"
    magic = docs / "ncert_eemh1ps_math_magic.pdf"
    if mela.exists():
        hits = extract_learning_outcomes_from_pdf(mela, keyword_filter="We the Travellers", max_pages=16)
        assert any(h["page"] == 15 for h in hits)
    if magic.exists():
        hits = extract_learning_outcomes_from_pdf(magic, keyword_filter="The Fish Tale", max_pages=8)
        assert any(h["page"] in (6, 7) for h in hits)
