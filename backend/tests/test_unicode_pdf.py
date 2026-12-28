"""Tests for cross-platform English, Hindi (Devanagari), Gujarati & math PDF rendering."""

from __future__ import annotations

import re
import base64
import zlib
from pathlib import Path

from fastapi.testclient import TestClient
from pypdf import PdfReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics

from app.services.unicode_pdf import (
    FONT_DEVANAGARI,
    FONT_DEVANAGARI_BOLD,
    FONT_GUJARATI,
    FONT_GUJARATI_BOLD,
    FONT_MATH,
    FONT_SANS,
    FONT_SANS_BOLD,
    FONTS_DIR,
    check_text_coverage,
    format_multilingual_xml,
    get_font_status,
    is_shaping_available,
    make_paragraph,
    register_learnlens_fonts,
    segment_by_font,
)

HINDI_SAMPLE = "विद्यार्थी गणित का अभ्यास कर रहे हैं।"
GUJARATI_SAMPLE = "વિદ્યાર્થીઓ ગણિતનો અભ્યાસ કરી રહ્યા છે."
ENGLISH_SAMPLE = "Mathematics Assessment — Grade 5"
MIXED_SAMPLE = "Class 5 गणित અને ગણિત Assessment"
MATH_SAMPLE = "a ≤ b, x ≠ y, √16 = 4, 3 × 4 ÷ 2 = 6, π ≈ 3.14 (₹50) • 90° x² + y³ = ½"


def _has_actual_text_utf16(pdf_bytes: bytes, needle: str) -> bool:
    """Return True if any PDF page content stream contains needle in /ActualText UTF-16BE."""
    import io

    needle_hex = needle.encode("utf-16-be").hex().upper()
    reader = PdfReader(io.BytesIO(pdf_bytes))
    for page in reader.pages:
        contents = page.get_contents()
        if contents is None:
            continue
        decoded = contents.get_data().decode("latin1", errors="ignore")
        if "/ActualText" in decoded and needle_hex in decoded.upper():
            return True
    return False

def test_bundled_noto_fonts_and_ofl_license_present() -> None:
    expected = (
        "NotoSans-Regular.ttf",
        "NotoSans-Bold.ttf",
        "NotoSansDevanagari-Regular.ttf",
        "NotoSansDevanagari-Bold.ttf",
        "NotoSansGujarati-Regular.ttf",
        "NotoSansGujarati-Bold.ttf",
        "NotoSansMath-Regular.ttf",
        "OFL.txt",
        "NOTICES.txt",
    )
    for filename in expected:
        path = FONTS_DIR / filename
        assert path.is_file() and path.stat().st_size > 0, f"Missing bundled asset: {path}"
    ofl_text = (FONTS_DIR / "OFL.txt").read_text(encoding="utf-8")
    assert "SIL OPEN FONT LICENSE Version 1.1" in ofl_text


def test_font_registration_and_harfbuzz_shaping_active() -> None:
    status = get_font_status()
    assert status.bundled_fonts_loaded is True
    assert status.primary_regular == FONT_SANS
    assert status.primary_bold == FONT_SANS_BOLD
    assert status.shaping_available is True
    assert is_shaping_available() is True
    for expected in (
        FONT_SANS,
        FONT_SANS_BOLD,
        FONT_DEVANAGARI,
        FONT_DEVANAGARI_BOLD,
        FONT_GUJARATI,
        FONT_GUJARATI_BOLD,
        FONT_MATH,
    ):
        assert expected in status.registered_fonts
        assert pdfmetrics.getFont(expected) is not None


def test_glyph_coverage_hindi_gujarati_english_mixed_and_math() -> None:
    for sample, required_font in (
        (HINDI_SAMPLE, FONT_DEVANAGARI),
        ("०१२३४५६७८९॥", FONT_DEVANAGARI),
        (GUJARATI_SAMPLE, FONT_GUJARATI),
        ("૦૧૨૩૪૫૬૭૮૯", FONT_GUJARATI),
        (ENGLISH_SAMPLE, FONT_SANS),
        (MATH_SAMPLE, FONT_MATH),
    ):
        cov = check_text_coverage(sample)
        assert cov["fully_covered"] is True, f"Missing glyphs in {sample!r}: {cov['missing']}"
        assert required_font in cov["fonts_used"]

    mixed_cov = check_text_coverage(MIXED_SAMPLE)
    assert mixed_cov["fully_covered"] is True
    assert {FONT_SANS, FONT_DEVANAGARI, FONT_GUJARATI}.issubset(set(mixed_cov["fonts_used"]))


def test_script_segmentation_and_bold_routing() -> None:
    runs = segment_by_font(MIXED_SAMPLE, bold=False)
    fonts = [fn for fn, _ in runs]
    assert FONT_SANS in fonts
    assert FONT_DEVANAGARI in fonts
    assert FONT_GUJARATI in fonts

    bold_runs = segment_by_font(MIXED_SAMPLE, bold=True)
    bold_fonts = [fn for fn, _ in bold_runs]
    assert FONT_SANS_BOLD in bold_fonts
    assert FONT_DEVANAGARI_BOLD in bold_fonts
    assert FONT_GUJARATI_BOLD in bold_fonts

    # XML formatting escapes special characters safely without breaking font tags
    xml = format_multilingual_xml("a < b & गणित > 0")
    assert "&lt;" in xml and "&amp;" in xml and "&gt;" in xml
    assert f'name="{FONT_DEVANAGARI}"' in xml


def test_missing_fonts_dir_falls_back_gracefully(tmp_path: Path) -> None:
    reg, bold = register_learnlens_fonts(fonts_dir=tmp_path)
    assert reg == "Helvetica"
    assert bold == "Helvetica-Bold"


def test_multilingual_mixed_font_tokens_build_without_corruption() -> None:
    from io import BytesIO
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate

    reg, _ = register_learnlens_fonts()
    style = ParagraphStyle("mixed", fontName=reg, fontSize=11, leading=16, shaping=1)
    edge_text = f"Edge: (गणित), 1.विद्यार्थी, {MATH_SAMPLE}, છે. વિદ્યાર્થીઓ"
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4)
    doc.build([make_paragraph(edge_text, style)])
    pdf_bytes = buf.getvalue()
    assert pdf_bytes.startswith(b"%PDF")
    assert _has_actual_text_utf16(pdf_bytes, "विद्यार्थी")
    assert _has_actual_text_utf16(pdf_bytes, "વિદ્યાર્થીઓ")


def _setup_multilingual_assessment(
    client: TestClient,
    *,
    num_questions: int = 4,
    extra_students: int = 1,
) -> tuple[dict, list[dict]]:
    cls = client.post(
        "/api/v1/classes",
        json={
            "grade": "Class 5",
            "subject": "Mathematics",
            "section": "A",
            "academic_year": "2026-2027",
        },
    ).json()

    student_rows = [
        {"name": "Aarav Patel (आराव पटेल / આરવ પટેલ)", "roll_number": "01"},
        {"name": "Ananya Sharma (अनन्या शर्मा / અનન્યા શર્મા)", "roll_number": "02"},
    ]
    for i in range(3, 3 + extra_students - 1):
        student_rows.append({"name": f"Student {i} (विद्यार्थी / વિદ્યાર્થી)", "roll_number": f"{i:02d}"})

    students = []
    for row in student_rows:
        r = client.post(f"/api/v1/classes/{cls['id']}/students", json=row)
        assert r.status_code == 201
        students.append(r.json())

    asm = client.post(
        "/api/v1/assessments",
        json={
            "class_id": cls["id"],
            "title": f"{ENGLISH_SAMPLE} • {MIXED_SAMPLE}",
            "subject": "Mathematics",
            "selected_skills": ["Fractions"],
            "difficulty": "easy",
            "question_count": num_questions,
            "instructions": f"{HINDI_SAMPLE} {GUJARATI_SAMPLE}",
            "question_types": ["mcq_single"],
        },
    ).json()

    gen = client.post(f"/api/v1/assessments/{asm['id']}/generate-questions", json={"seed": 42})
    assert gen.status_code == 200
    questions = gen.json()["questions"]

    # Populate realistic English, Hindi, Gujarati, mixed, and math-symbol content
    samples = [
        (
            f"{HINDI_SAMPLE} यदि x = 4 हो तो √16 + 3 × 2 = ?",
            {"A": "10 (दस)", "B": "8 (आठ)", "C": "12 (बारह)", "D": "6 (छह)"},
            "A",
            f"सही उत्तर: √16 = 4 और 4 + 6 = 10। {HINDI_SAMPLE}",
            {"B": "3 × 2 जोड़ना भूल गए।", "C": "गुणा में त्रुटि।", "D": "केवल गुणा किया।"},
        ),
        (
            f"{GUJARATI_SAMPLE} જો a ≤ b અને x ≠ y, તો ₹50 + ₹25 = ?",
            {"A": "₹65", "B": "₹75 (પંચોતેર)", "C": "₹85", "D": "₹70"},
            "B",
            f"સાચો જવાબ: ₹50 + ₹25 = ₹75. {GUJARATI_SAMPLE}",
            {"A": "સરવાળામાં ભૂલ.", "C": "₹10 વધારે ગણ્યા.", "D": "₹5 ઓછા ગણ્યા."},
        ),
        (
            f"{MIXED_SAMPLE}: 1/2 + 1/4 = ? (अर्थात ½ + ¼)",
            {"A": "¾ (तीन चौथाई / પોણું)", "B": "⅔", "C": "⅖", "D": "½"},
            "A",
            f"{MIXED_SAMPLE} — समान हर 4 करने पर 2/4 + 1/4 = 3/4 (¾).",
            {"B": "अंश और हर सीधे जोड़े।", "C": "गलत लघुत्तम।", "D": "¼ छोड़ दिया।"},
        ),
        (
            f"{ENGLISH_SAMPLE}: Check π ≈ 3.14, angle 90°, x² + y³ = 12 (when x=2, y=2).",
            {"A": "True (सही / સાચું)", "B": "False (गलत / ખોટું)", "C": "Undefined", "D": "Cannot say"},
            "A",
            f"2² + 2³ = 4 + 8 = 12. (सही / સાચું)",
            {"B": "2³ = 8, not 6.", "C": "Both terms are defined.", "D": "Exact values given."},
        ),
    ]

    for idx, q in enumerate(questions):
        qtext, opts, correct, expl, misc = samples[idx % len(samples)]
        if idx >= len(samples):
            qtext = f"[Q{idx + 1}] {qtext}"
        patch = client.patch(
            f"/api/v1/assessments/{asm['id']}/questions/{q['id']}",
            json={
                "question_text": qtext,
                "options": opts,
                "correct_option": correct,
                "explanation": expl,
                "misconception_mappings": misc,
            },
        )
        assert patch.status_code == 200, patch.text

    val = client.post(f"/api/v1/assessments/{asm['id']}/validate")
    assert val.status_code == 200 and val.json()["is_valid"] is True
    app = client.post(f"/api/v1/assessments/{asm['id']}/approve")
    assert app.status_code == 200
    return asm, students


def test_four_multilingual_pdfs_unicode_and_multipage_overflow(client: TestClient) -> None:
    asm, students = _setup_multilingual_assessment(client, num_questions=10, extra_students=2)

    # 1. Individual student worksheet PDF
    stu_resp = client.get(f"/api/v1/assessments/{asm['id']}/worksheets/{students[0]['id']}/pdf")
    assert stu_resp.status_code == 200 and stu_resp.content.startswith(b"%PDF")
    assert len(PdfReader(__import__("io").BytesIO(stu_resp.content)).pages) >= 2  # verifies overflow pagination
    for phrase in (HINDI_SAMPLE, GUJARATI_SAMPLE, ENGLISH_SAMPLE, MIXED_SAMPLE):
        assert _has_actual_text_utf16(stu_resp.content, phrase), f"Missing ActualText {phrase!r} in student PDF"

    # 2. Combined class worksheet PDF
    cls_resp = client.get(f"/api/v1/assessments/{asm['id']}/worksheets/pdf")
    assert cls_resp.status_code == 200 and cls_resp.content.startswith(b"%PDF")
    cls_pages = len(PdfReader(__import__("io").BytesIO(cls_resp.content)).pages)
    assert cls_pages >= 4  # 2 students × 2 pages each
    assert _has_actual_text_utf16(cls_resp.content, "आराव पटेल")
    assert _has_actual_text_utf16(cls_resp.content, "અનન્યા શર્મા")

    # 3. Teacher answer key PDF
    key_resp = client.get(f"/api/v1/assessments/{asm['id']}/answer-key/pdf")
    assert key_resp.status_code == 200 and key_resp.content.startswith(b"%PDF")
    for phrase in (HINDI_SAMPLE, GUJARATI_SAMPLE, MIXED_SAMPLE):
        assert _has_actual_text_utf16(key_resp.content, phrase), f"Missing ActualText {phrase!r} in answer key PDF"
    assert _has_actual_text_utf16(key_resp.content, "સરવાળામાં ભૂલ")

    # Verify bundled Noto fonts are embedded inside the PDF (zero Helvetica dependency)
    raw = stu_resp.content
    assert b"NotoSans" in raw
    assert b"NotoSansDevanagari" in raw
    assert b"NotoSansGujarati" in raw
