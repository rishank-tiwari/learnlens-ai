"""End-to-end tests for offline question generation, validation, approval, QR & PDFs."""

from fastapi.testclient import TestClient

from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.services.question_validator import validate_assessment_questions


def _setup_class_students_assessment(
    client: TestClient, *, question_count: int = 5, subject: str = "Mathematics", skills: list[str] | None = None
) -> tuple[dict, list[dict], dict]:
    cls = client.post(
        "/api/v1/classes",
        json={
            "grade": "Grade 5",
            "subject": subject,
            "section": "A",
            "academic_year": "2026-2027",
        },
    ).json()

    students = []
    for roll, name in [("01", "Aarav Patel"), ("02", "Maya Singh")]:
        students.append(
            client.post(
                f"/api/v1/classes/{cls['id']}/students",
                json={"name": name, "roll_number": roll},
            ).json()
        )

    asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": "Fractions Check",
            "subject": subject,
            "topic": "Equivalent fractions",
            "selected_skills": skills or ["Fractions & decimals"],
            "difficulty": "balanced",
            "question_count": question_count,
            "format": "multiple_choice",
        },
    ).json()
    return cls, students, asm


def test_local_generator_status_reports_ready_without_api_keys(client: TestClient) -> None:
    resp = client.get("/api/v1/assessments/generator-status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["configured"] is True
    assert body["provider"] == "learnlens_local"
    assert body["required_env_vars"] == []
    assert body["message"] == "Question Generator — Ready"

    alias = client.get("/api/v1/assessments/ai-status")
    assert alias.status_code == 200
    assert alias.json()["message"] == "Question Generator — Ready"


def test_full_local_generation_review_approval_qr_and_pdf_pipeline(client: TestClient) -> None:
    _cls, students, asm = _setup_class_students_assessment(client, question_count=5)

    gen = client.post(
        f"/api/v1/assessments/{asm['id']}/generate-questions",
        json={"seed": 12345},
    )
    assert gen.status_code == 200, gen.text
    body = gen.json()
    assert body["status"] == "questions_ready"
    assert body["validation"]["is_valid"] is True
    assert len(body["questions"]) == 5
    assert body["generation_stats"]["seed"] == 12345

    # Verify generation history persisted
    hist = client.get(f"/api/v1/assessments/{asm['id']}/generation-history")
    assert hist.status_code == 200
    assert len(hist.json()) == 1
    assert hist.json()[0]["generated_count"] == 5

    # Issuing worksheets before teacher approval must fail
    pre_issue = client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue")
    assert pre_issue.status_code == 422

    # Edit question 1 and regenerate question 2
    q1 = body["questions"][0]
    edited = client.patch(
        f"/api/v1/assessments/{asm['id']}/questions/{q1['id']}",
        json={"explanation": "Updated clear teacher explanation."},
    )
    assert edited.status_code == 200
    assert edited.json()["question"]["explanation"] == "Updated clear teacher explanation."
    assert edited.json()["validation"]["is_valid"] is True

    q2 = body["questions"][1]
    regen = client.post(
        f"/api/v1/assessments/{asm['id']}/questions/{q2['id']}/regenerate"
    )
    assert regen.status_code == 200
    assert regen.json()["question"]["question_text"] != q2["question_text"]

    # Teacher approves assessment
    approved = client.post(f"/api/v1/assessments/{asm['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    # Issue worksheets — unique opaque QR tokens, zero PII inside token
    issued = client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue")
    assert issued.status_code == 200
    ws_body = issued.json()
    assert ws_body["status"] == "ready_to_print"
    assert ws_body["issued_new_count"] == 2
    tokens = [w["qr_token"] for w in ws_body["worksheets"]]
    assert len(set(tokens)) == 2
    for token in tokens:
        assert token.startswith("ll_")
        assert "aarav" not in token.lower()
        assert "maya" not in token.lower()

    # Re-issuing must reuse existing tokens without creating duplicates
    reissued = client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue")
    assert reissued.status_code == 200
    assert reissued.json()["issued_new_count"] == 0
    assert [w["qr_token"] for w in reissued.json()["worksheets"]] == tokens

    # Combined class worksheet PDF, individual PDF, and answer key PDF
    class_pdf = client.get(f"/api/v1/assessments/{asm['id']}/worksheets/pdf")
    assert class_pdf.status_code == 200
    assert class_pdf.content.startswith(b"%PDF")

    student_pdf = client.get(
        f"/api/v1/assessments/{asm['id']}/worksheets/{students[0]['id']}/pdf"
    )
    assert student_pdf.status_code == 200
    assert student_pdf.content.startswith(b"%PDF")

    key_pdf = client.get(f"/api/v1/assessments/{asm['id']}/answer-key/pdf")
    assert key_pdf.status_code == 200
    assert key_pdf.content.startswith(b"%PDF")


def test_validator_flags_bad_questions_and_math_mismatch() -> None:
    asm = Assessment(
        id="asm-unit",
        class_id="cls-unit",
        title="Unit Test Check",
        subject="Mathematics",
        selected_skills=["Fractions & decimals"],
        difficulty="balanced",
        question_count=2,
    )
    bad_q = AssessmentQuestion(
        id="qst-unit-1",
        assessment_id="asm-unit",
        question_order=1,
        question_type="mcq_single",
        question_text="Which option equals one half?",
        options={"A": "1/2", "B": "1/2", "C": "1/3", "D": "1/4"},
        correct_option="A",
        explanation="1/2 equals one half.",
        skill="Fractions & decimals",
        difficulty="balanced",
        misconception_mappings={
            "A": "Wrongly set on correct choice",
            "B": "Valid note",
            "C": "Valid note",
            "D": "Valid note",
        },
    )
    bad_math = AssessmentQuestion(
        id="qst-unit-2",
        assessment_id="asm-unit",
        question_order=2,
        question_type="numerical",
        question_text="Compute 6 * 7",
        options={},
        correct_option="43",
        explanation="Incorrectly computed.",
        skill="Fractions & decimals",
        difficulty="easy",
        misconception_mappings={},
        answer_data={"expected_answer": "43", "math_expr": "6 * 7", "expected_numeric": "43"},
    )
    report = validate_assessment_questions(asm, [bad_q, bad_math])
    assert report.is_valid is False
    codes = {i.code for i in report.issues}
    assert "duplicate_option" in codes
    assert "misconception_on_correct_option" in codes
    assert "math_recomputation_mismatch" in codes
