"""Regression tests for security hardening, QR verification, Unicode PDFs, and quality fixes."""

import json
from pathlib import Path
import random

from fastapi.testclient import TestClient

from app.core.config import Settings, get_settings
from app.services.generator.base import GenerationConfig
from app.services.generator.engines.english import EnglishEngine
from app.services.generator.engines.general_knowledge import GeneralKnowledgeEngine
from app.services.worksheet_service import _safe_filename_part


def test_admin_endpoints_require_api_key_and_fail_closed_in_production(
    client: TestClient, test_settings: Settings
) -> None:
    # 1. Production without ADMIN_API_KEY must fail closed (503)
    prod_unset = test_settings.model_copy(
        update={"environment": "production", "admin_api_key": None}
    )
    client.app.dependency_overrides[get_settings] = lambda: prod_unset  # type: ignore[attr-defined]
    r_prod = client.get("/api/v1/admin/curriculum/import-history")
    assert r_prod.status_code == 503

    # 2. Configured key rejects missing/wrong header (401) and accepts valid header (200)
    secured = test_settings.model_copy(
        update={"environment": "production", "admin_api_key": "test-admin-secret-key"}
    )
    client.app.dependency_overrides[get_settings] = lambda: secured  # type: ignore[attr-defined]
    assert client.get("/api/v1/admin/curriculum/import-history").status_code == 401
    assert (
        client.get(
            "/api/v1/admin/curriculum/import-history",
            headers={"X-Admin-API-Key": "wrong-key"},
        ).status_code
        == 401
    )
    assert (
        client.get(
            "/api/v1/admin/curriculum/import-history",
            headers={"X-Admin-API-Key": "test-admin-secret-key"},
        ).status_code
        == 200
    )


def test_qr_token_verification_and_non_mcq_unicode_pdfs(client: TestClient) -> None:
    # Create class + student with special chars in roll to test filename sanitization
    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Grade 5", "subject": "Hindi", "section": "A", "academic_year": "2026-2027"},
    ).json()
    stu = client.post(
        f"/api/v1/classes/{cls['id']}/students",
        json={"name": "Test Student", "roll_number": "01/A"},
    ).json()

    asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": "हिन्दी व्याकरण जाँच",
            "subject": "Hindi",
            "selected_skills": ["व्याकरण"],
            "difficulty": "medium",
            "question_count": 3,
            "question_types": ["mcq_single"],
        },
    ).json()

    gen = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 111})
    assert gen.status_code == 200, gen.text
    # Unlinked curriculum must NEVER claim syllabus_verified=True
    assert gen.json()["questions"][0]["provenance"]["syllabus_verified"] is False

    assert client.post(f"/api/v1/assessments/{asm['id']}/approve").status_code == 200
    issued = client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue").json()
    token = issued["worksheets"][0]["qr_token"]

    # Valid QR token verifies cleanly with zero PII inside the token itself
    ver = client.get(f"/api/v1/worksheets/verify-qr/{token}")
    assert ver.status_code == 200
    vbody = ver.json()
    assert vbody["valid"] is True
    assert vbody["assessment_id"] == asm["id"]
    assert vbody["student_id"] == stu["id"]
    assert vbody["pii_in_qr_token"] is False

    # Unknown token returns 404
    assert client.get("/api/v1/worksheets/verify-qr/ll_nonexistent_token").status_code == 404

    # Hindi Devanagari PDFs render cleanly as valid %PDF bytes
    ws_pdf = client.get(f"/api/v1/assessments/{asm['id']}/worksheets/{stu['id']}/pdf")
    assert ws_pdf.status_code == 200 and ws_pdf.content.startswith(b"%PDF")
    assert "/" not in ws_pdf.headers["content-disposition"].split("filename=")[-1]

    ak_pdf = client.get(f"/api/v1/assessments/{asm['id']}/answer-key/pdf")
    assert ak_pdf.status_code == 200 and ak_pdf.content.startswith(b"%PDF")

    assert _safe_filename_part('01/../"evil') == "01-evil"


def test_gk_supports_is_specific_and_english_punctuation_has_variety() -> None:
    gk = GeneralKnowledgeEngine()
    math_cfg = GenerationConfig(
        subject="Mathematics", subject_code="MATH", engine_key="mathematics", grade_number=5
    )
    gk_cfg = GenerationConfig(
        subject="General Knowledge", subject_code="GK", engine_key="general_knowledge", grade_number=5
    )
    assert gk.supports(math_cfg) is False
    assert gk.supports(gk_cfg) is True

    eng = EnglishEngine()
    eng_cfg = GenerationConfig(
        subject="English", subject_code="ENG", engine_key="english", grade_number=5, question_types=["mcq_single"]
    )
    seen_stems: set[str] = set()
    for seed in range(1, 50):
        item = eng.generate(eng_cfg, count=1, rng=random.Random(seed))[0]
        if "punctuat" in item.question_text.lower() or "comma" in item.question_text.lower() or "quotation" in item.question_text.lower():
            seen_stems.add(item.question_text)
    assert len(seen_stems) >= 3


def test_syllabus_verified_provenance_true_only_when_all_three_verified(client: TestClient) -> None:
    seed_path = (
        Path(__file__).resolve().parent.parent
        / "app"
        / "data"
        / "curriculum_packs"
        / "registry_seed.json"
    )
    pack = json.loads(seed_path.read_text(encoding="utf-8"))
    client.post("/api/v1/admin/curriculum/import", json={"source_format": "json", "pack": pack})
    boards = {b["code"]: b for b in client.get("/api/v1/curriculum/boards").json()}
    cbse = boards["CBSE"]
    g5 = next(g for g in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades").json() if g["grade_number"] == 5)
    math_sub = next(s for s in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades/{g5['id']}/subjects").json() if s["code"] == "MATH")
    ch = client.get(
        f"/api/v1/curriculum/subjects/{math_sub['subject_id']}/chapters",
        params={"board_id": cbse["id"], "grade_id": g5["id"]},
    ).json()[0]
    tp = client.get(f"/api/v1/curriculum/chapters/{ch['id']}/topics").json()[0]
    lo_id = tp["learning_outcomes"][0]["id"]

    evidence = {
        "verified_by": "QA Reviewer",
        "source_document": "NCERT Math-Magic Book 5",
        "page_references": "pp. 1-15",
        "curriculum_version": "CBSE-Test-v1",
    }
    client.post(f"/api/v1/admin/curriculum/chapters/{ch['id']}/verify", json=evidence)
    client.post(f"/api/v1/admin/curriculum/topics/{tp['id']}/verify", json=evidence)

    cls = client.post(
        "/api/v1/classes",
        json={"grade": "Grade 5", "subject": "Mathematics", "section": "V", "academic_year": "2026-2027"},
    ).json()
    asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": "Provenance Gate Check",
            "subject": "Mathematics",
            "selected_skills": ["Arithmetic fluency"],
            "question_count": 2,
            "board_id": cbse["id"],
            "grade_id": g5["id"],
            "subject_id": math_sub["subject_id"],
            "chapter_id": ch["id"],
            "topic_id": tp["id"],
        },
    ).json()

    # Before LO is verified -> syllabus_verified MUST be False
    g1 = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 11})
    assert g1.status_code == 200
    assert g1.json()["questions"][0]["provenance"]["syllabus_verified"] is False

    # After LO is verified -> syllabus_verified becomes True
    client.post(f"/api/v1/admin/curriculum/learning-outcomes/{lo_id}/verify", json=evidence)
    g2 = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 12})
    assert g2.status_code == 200
    assert g2.json()["questions"][0]["provenance"]["syllabus_verified"] is True
