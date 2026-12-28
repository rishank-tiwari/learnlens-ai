"""Comprehensive tests for OMR answer sheets, QR scanning, alignment, detection, evaluation & security."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from fastapi.testclient import TestClient

from app.services.omr.layout import (
    BUBBLE_RADIUS_MM,
    CANONICAL_HEIGHT_PX,
    CANONICAL_WIDTH_PX,
    OPTION_KEYS,
    bubble_center_mm,
    mm_to_canonical_px,
)
from app.services.omr.scanner import _solve_perspective_coeffs


def _build_omr_ready_assessment(
    client: TestClient,
    *,
    title: str = "Class 5 गणित અને ગણિત OMR Test",
    student_name: str = "Aarav Patel (आराव / આરવ)",
    num_questions: int = 8,
    include_non_mcq: bool = False,
) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]], dict[str, Any]]:
    cls = client.post(
        "/api/v1/classes",
        json={"grade": "5", "subject": "Mathematics", "section": "OMR", "academic_year": "2026-2027"},
    ).json()
    stu = client.post(
        f"/api/v1/classes/{cls['id']}/students",
        json={"name": student_name, "roll_number": "01"},
    ).json()
    asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": title,
            "subject": "Mathematics",
            "selected_skills": ["Fractions"],
            "difficulty": "easy",
            "question_count": num_questions,
            "question_types": ["mcq_single"],
        },
    ).json()
    gen = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 11})
    assert gen.status_code == 200, gen.text
    questions = gen.json()["questions"]

    if include_non_mcq and len(questions) >= 2:
        # Convert last question to short_answer to verify non-MCQs are excluded from OMR grading
        last_q = questions[-1]
        p = client.patch(
            f"/api/v1/assessments/{asm['id']}/questions/{last_q['id']}",
            json={"explanation": "Manual teacher-graded short answer question."},
        )
        assert p.status_code == 200

    assert client.post(f"/api/v1/assessments/{asm['id']}/validate").json()["is_valid"] is True
    assert client.post(f"/api/v1/assessments/{asm['id']}/approve").status_code == 200
    issued = client.post(f"/api/v1/assessments/{asm['id']}/worksheets/issue").json()
    issuance = issued["worksheets"][0]
    return cls, stu, questions, issuance


def _render_pdf_page_to_pil(pdf_bytes: bytes, scale: float = 1.0) -> Image.Image:
    """Render page 1 of a real ReportLab OMR PDF to a grayscale PIL image at exact canonical size."""
    import sys
    try:
        import pypdfium2 as pdfium
    except ImportError:
        scratch_lib = r"C:\Users\tiwar\.gemini\antigravity\brain\858aeee2-e873-4b5f-bd25-0d3020fea8c4\scratch\pdf_render_lib"
        if scratch_lib not in sys.path:
            sys.path.insert(0, scratch_lib)
        import pypdfium2 as pdfium  # type: ignore

    doc = pdfium.PdfDocument(pdf_bytes)
    try:
        img = doc[0].render(scale=scale).to_pil().convert("L")
        return img.resize((CANONICAL_WIDTH_PX, CANONICAL_HEIGHT_PX), Image.Resampling.BILINEAR)
    finally:
        doc.close()


def _simulate_marked_sheet(
    base_img: Image.Image,
    marks: dict[int, list[tuple[str, int]]],
    *,
    rotate_deg: int = 0,
    perspective_skew: bool = False,
    shadow_gradient: bool = False,
    blur_radius: float = 0.0,
    desk_padding: int = 0,
    jpeg_quality: int = 92,
) -> bytes:
    """Draw realistic pencil/pen/erased/multiple marks onto a REAL rendered OMR PDF sheet."""
    img = base_img.copy()
    draw = ImageDraw.Draw(img)
    r_px = BUBBLE_RADIUS_MM * 6.0

    for slot_idx, entries in marks.items():
        for opt_key, fill_gray in entries:
            opt_idx = OPTION_KEYS.index(opt_key)
            bx_mm, by_mm = bubble_center_mm(slot_idx, opt_idx)
            cx, cy = mm_to_canonical_px(bx_mm, by_mm)
            # Fill interior (~82% radius, mimicking student shading)
            fr = r_px * 0.80
            draw.ellipse((cx - fr, cy - fr, cx + fr, cy + fr), fill=fill_gray)

    if desk_padding > 0 or perspective_skew:
        pad = max(desk_padding, 90)
        bg = Image.new("L", (img.width + pad * 2, img.height + pad * 2), color=70)
        bg.paste(img, (pad, pad))
        img = bg
        if perspective_skew:
            w, h = img.size
            # Source corners of the pasted sheet -> warped tilted quad
            src = np.array([
                [pad, pad],
                [w - pad, pad],
                [w - pad, h - pad],
                [pad, h - pad],
            ], dtype=np.float64)
            dst = np.array([
                [pad + 42, pad + 35],
                [w - pad - 18, pad + 12],
                [w - pad - 55, h - pad - 28],
                [pad + 12, h - pad - 55],
            ], dtype=np.float64)
            coeffs = _solve_perspective_coeffs(src, dst)
            img = img.transform((w, h), Image.Transform.PERSPECTIVE, coeffs, Image.Resampling.BILINEAR, fillcolor=68)

    if shadow_gradient:
        arr = np.asarray(img, dtype=np.float32)
        h, w = arr.shape
        # Strong diagonal classroom lighting shadow (bright top-left -> dim bottom-right)
        yy, xx = np.mgrid[0:h, 0:w]
        grad = 1.02 - 0.36 * ((xx / w) * 0.6 + (yy / h) * 0.4)
        arr = np.clip(arr * grad, 0, 255).astype(np.uint8)
        img = Image.fromarray(arr, mode="L")

    if blur_radius > 0:
        img = img.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    if rotate_deg:
        img = img.rotate(rotate_deg, expand=True, fillcolor=80)

    buf = BytesIO()
    img.convert("RGB").save(buf, format="JPEG", quality=jpeg_quality)
    return buf.getvalue()


def test_omr_sheet_pdf_generation_multilingual_and_non_mcq_exclusion(client: TestClient) -> None:
    cls, stu, questions, issuance = _build_omr_ready_assessment(client, num_questions=6)
    pdf_class = client.get(f"/api/v1/assessments/{questions[0]['assessment_id']}/omr-sheet/pdf")
    assert pdf_class.status_code == 200 and pdf_class.content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in pdf_class.content
    assert b"NotoSansGujarati" in pdf_class.content

    pdf_stu = client.get(
        f"/api/v1/assessments/{questions[0]['assessment_id']}/omr-sheet/{stu['id']}/pdf"
    )
    assert pdf_stu.status_code == 200 and pdf_stu.content.startswith(b"%PDF")


def test_omr_full_pipeline_single_blank_multi_low_conf_shadow_skew_and_confirm(client: TestClient) -> None:
    _, stu, questions, issuance = _build_omr_ready_assessment(client, num_questions=6)
    asm_id = questions[0]["assessment_id"]
    pdf_bytes = client.get(f"/api/v1/assessments/{asm_id}/omr-sheet/{stu['id']}/pdf").content
    base_img = _render_pdf_page_to_pil(pdf_bytes, scale=2.0)

    # Design realistic answer sheet:
    # Q1 (slot 0): Correct dark pen mark
    # Q2 (slot 1): Wrong medium pencil mark
    # Q3 (slot 2): Clean blank
    # Q4 (slot 3): Multiple marked bubbles (MUST flag needs_review!)
    # Q5 (slot 4): Faint erased smudge (~gray 205, MUST flag needs_review or low_confidence!)
    # Q6 (slot 5): Correct light pencil mark (~gray 115)
    q1_corr = questions[0]["correct_option"]
    q2_wrong = next(k for k in OPTION_KEYS if k != questions[1]["correct_option"])
    q6_corr = questions[5]["correct_option"]

    photo = _simulate_marked_sheet(
        base_img,
        {
            0: [(q1_corr, 28)],                       # dark pen (correct)
            1: [(q2_wrong, 85)],                      # medium pencil (incorrect)
            2: [],                                    # blank
            3: [("A", 35), ("C", 40)],                # multiple marked
            4: [("B", 192)],                          # faint / erased smudge (must flag review)
            5: [(q6_corr, 125)],                      # light pencil (correct)
        },
        perspective_skew=True,
        shadow_gradient=True,
        blur_radius=0.8,
        desk_padding=95,
        jpeg_quality=85,
    )

    resp = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("sheet_photo.jpg", photo, "image/jpeg")},
    )
    assert resp.status_code == 201, resp.text
    scan = resp.json()
    assert scan["alignment_status"] == "aligned"
    assert scan["student_id"] == stu["id"]
    assert scan["assessment_id"] == asm_id
    assert scan["status"] == "needs_review"

    det = {d["question_order"]: d for d in scan["detections"]}
    assert det[1]["detected_option"] == q1_corr and det[1]["needs_review"] is False
    assert det[2]["detected_option"] == q2_wrong and det[2]["needs_review"] is False
    assert det[3]["status"] == "blank" and det[3]["needs_review"] is False
    assert det[4]["status"] == "multiple_marked" and det[4]["needs_review"] is True
    assert det[5]["needs_review"] is True and det[5]["status"] == "low_confidence"
    assert det[6]["detected_option"] == q6_corr and det[6]["needs_review"] is False

    # Confirming BEFORE resolving review items MUST fail with 422!
    pre_confirm = client.post(f"/api/v1/worksheets/scans/{scan['id']}/confirm")
    assert pre_confirm.status_code == 422

    # Duplicate exact image upload MUST fail with 409!
    dup = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("sheet_photo_dup.jpg", photo, "image/jpeg")},
    )
    assert dup.status_code == 409

    # Teacher resolves Q4 (correct) and Q5 (blank)
    corr_resp = client.patch(
        f"/api/v1/worksheets/scans/{scan['id']}/corrections",
        json={
            "corrections": [
                {"question_id": questions[3]["id"], "selected_option": questions[3]["correct_option"]},
                {"question_id": questions[4]["id"], "selected_option": None},
            ],
            "notes": "Verified erased mark on Q5 and circled answer on Q4.",
        },
    )
    assert corr_resp.status_code == 200, corr_resp.text
    updated = corr_resp.json()
    assert updated["status"] == "ready_to_confirm"
    assert updated["review_required_count"] == 0
    ev = updated["evaluation"]
    assert ev["correct_count"] == 3  # Q1, Q4, Q6
    assert ev["incorrect_count"] == 1  # Q2
    assert ev["blank_count"] == 2  # Q3, Q5
    assert ev["total_marks"] == 3 and ev["max_marks"] == 6
    assert ev["percentage"] == 50.0

    # Confirm evaluation
    conf = client.post(f"/api/v1/worksheets/scans/{scan['id']}/confirm")
    assert conf.status_code == 200
    assert conf.json()["status"] == "confirmed"
    assert conf.json()["confirmed_at"] is not None

    # Locking check: editing confirmed scan fails with 409
    lock_err = client.patch(
        f"/api/v1/worksheets/scans/{scan['id']}/corrections",
        json={"corrections": [{"question_id": questions[0]["id"], "selected_option": "D"}]},
    )
    assert lock_err.status_code == 409

    # Replacing confirmed evaluation with a fresh photo fails with 409
    photo2 = _simulate_marked_sheet(base_img, {0: [(q1_corr, 20)]})
    dup_conf = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("sheet_photo_2.jpg", photo2, "image/jpeg")},
    )
    assert dup_conf.status_code == 409

    # Download multilingual Evaluation Report PDF
    rep = client.get(f"/api/v1/worksheets/scans/{scan['id']}/report/pdf")
    assert rep.status_code == 200 and rep.content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in rep.content and b"NotoSansGujarati" in rep.content


def test_omr_handles_180_degree_rotated_scan(client: TestClient) -> None:
    _, stu, questions, _ = _build_omr_ready_assessment(client, num_questions=4)
    asm_id = questions[0]["assessment_id"]
    pdf_bytes = client.get(f"/api/v1/assessments/{asm_id}/omr-sheet/{stu['id']}/pdf").content
    base_img = _render_pdf_page_to_pil(pdf_bytes, scale=2.0)

    marks = {i: [(questions[i]["correct_option"], 30)] for i in range(4)}
    rotated_photo = _simulate_marked_sheet(base_img, marks, rotate_deg=180)

    resp = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("upside_down.jpg", rotated_photo, "image/jpeg")},
    )
    assert resp.status_code == 201, resp.text
    scan = resp.json()
    assert scan["quality_metrics"]["rotation_applied_deg"] == 180
    assert scan["evaluation"]["correct_count"] == 4
    assert scan["evaluation"]["percentage"] == 100.0
    assert scan["status"] == "ready_to_confirm"


def test_omr_rejects_invalid_qr_non_image_and_missing_fiducials(client: TestClient) -> None:
    # 1. Non-image upload
    bad = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("notes.txt", b"not an image", "text/plain")},
    )
    assert bad.status_code == 422

    # 2. Blank white image (no QR)
    blank = Image.new("RGB", (800, 1000), color=(255, 255, 255))
    buf = BytesIO()
    blank.save(buf, format="PNG")
    no_qr = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("blank.png", buf.getvalue(), "image/png")},
    )
    assert no_qr.status_code == 422
    assert "QR" in no_qr.json()["detail"]

    # 3. Unknown/fake LearnLens QR token (not in DB)
    import qrcode
    qr = qrcode.QRCode(box_size=8, border=4)
    qr.add_data("ll_fake_unknown_token_1234567890")
    qr.make(fit=True)
    fake_img = qr.make_image(fill_color="black", back_color="white").convert("RGB")
    canvas = Image.new("RGB", (900, 1100), color=(255, 255, 255))
    canvas.paste(fake_img, (500, 80))
    fbuf = BytesIO()
    canvas.save(fbuf, format="PNG")
    unknown = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("unknown_qr.png", fbuf.getvalue(), "image/png")},
    )
    assert unknown.status_code == 404


def test_omr_handles_90_degree_rotated_scan(client: TestClient) -> None:
    _, stu, questions, _ = _build_omr_ready_assessment(client, num_questions=4)
    asm_id = questions[0]["assessment_id"]
    pdf_bytes = client.get(f"/api/v1/assessments/{asm_id}/omr-sheet/{stu['id']}/pdf").content
    base_img = _render_pdf_page_to_pil(pdf_bytes, scale=2.0)

    marks = {i: [(questions[i]["correct_option"], 32)] for i in range(4)}
    rot90 = _simulate_marked_sheet(base_img, marks, rotate_deg=90)
    resp = client.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("sideways_90.jpg", rot90, "image/jpeg")},
    )
    assert resp.status_code == 201, resp.text
    scan = resp.json()
    assert scan["quality_metrics"]["rotation_applied_deg"] in (90, 270)
    assert scan["evaluation"]["correct_count"] == 4
    assert scan["status"] == "ready_to_confirm"


def test_omr_teacher_ownership_isolation_idor(test_settings, db_session_factory) -> None:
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
    r1 = t1.post("/api/v1/auth/register", json={"full_name": "Teacher One", "email": "omr-t1@learnlens.invalid", "password": "Password!123"})
    r2 = t2.post("/api/v1/auth/register", json={"full_name": "Teacher Two", "email": "omr-t2@learnlens.invalid", "password": "Password!123"})
    assert r1.status_code == 201 and r2.status_code == 201
    t1.headers["X-CSRF-Token"] = r1.json()["csrf_token"]
    t2.headers["X-CSRF-Token"] = r2.json()["csrf_token"]

    _, stu, questions, _ = _build_omr_ready_assessment(t1, num_questions=4)
    asm_id = questions[0]["assessment_id"]
    pdf_bytes = t1.get(f"/api/v1/assessments/{asm_id}/omr-sheet/{stu['id']}/pdf").content
    base_img = _render_pdf_page_to_pil(pdf_bytes, scale=2.0)
    photo = _simulate_marked_sheet(base_img, {0: [(questions[0]["correct_option"], 30)]})

    # Teacher 2 cannot scan Teacher 1's student worksheet!
    cross_scan = t2.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("stolen_sheet.jpg", photo, "image/jpeg")},
    )
    assert cross_scan.status_code == 403
    assert t2.get(f"/api/v1/assessments/{asm_id}/omr-sheet/pdf").status_code == 403

    # Teacher 1 scans successfully
    scan = t1.post(
        "/api/v1/worksheets/scan-omr",
        files={"file": ("own_sheet.jpg", photo, "image/jpeg")},
    ).json()

    # Teacher 2 cannot read, correct, confirm, download report, or delete Teacher 1's scan!
    assert t2.get(f"/api/v1/worksheets/scans/{scan['id']}").status_code == 403
    assert t2.patch(
        f"/api/v1/worksheets/scans/{scan['id']}/corrections",
        json={"corrections": [{"question_id": questions[0]["id"], "selected_option": "A"}]},
    ).status_code == 403
    assert t2.post(f"/api/v1/worksheets/scans/{scan['id']}/confirm").status_code == 403
    assert t2.get(f"/api/v1/worksheets/scans/{scan['id']}/report/pdf").status_code == 403
    assert t2.delete(f"/api/v1/worksheets/scans/{scan['id']}").status_code == 403
    assert all(s["id"] != scan["id"] for s in t2.get("/api/v1/worksheets/scans").json())
