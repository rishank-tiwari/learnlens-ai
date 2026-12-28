"""Multilingual PDF export for structured Teaching Plans (English, Hindi & Gujarati)."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.assessment_question import AssessmentQuestion
from app.schemas.teaching_plan import TeachingPlanResponse
from app.services.unicode_pdf import (
    is_shaping_available,
    make_paragraph,
    make_rich_paragraph,
    register_learnlens_fonts,
)

_LABELS: dict[str, dict[str, str]] = {
    "en": {
        "kicker": "LEARNLENS AI  |  TEACHING PLAN",
        "objective": "Learning Objective",
        "gap": "Identified Learning Gap",
        "prior": "Required Prior Knowledge",
        "explanation": "Teaching Explanation",
        "activity": "Classroom Activity",
        "guided": "Guided Practice",
        "independent": "Independent Practice",
        "outcome": "Expected Learning Outcome",
        "followup": "Follow-up Activity",
        "steps": "Lesson Timeline & Activities",
        "questions": "Linked Practice Questions",
        "notes": "Teacher Notes",
    },
    "hi": {
        "kicker": "LEARNLENS AI  |  शिक्षण योजना",
        "objective": "सीखने का उद्देश्य",
        "gap": "पहचानी गई सीखने की कमी",
        "prior": "आवश्यक पूर्व ज्ञान",
        "explanation": "शिक्षण व्याख्या",
        "activity": "कक्षा गतिविधि",
        "guided": "मार्गदर्शित अभ्यास",
        "independent": "स्वतंत्र अभ्यास",
        "outcome": "अपेक्षित अधिगम प्रतिफल",
        "followup": "अनुवर्ती गतिविधि",
        "steps": "पाठ समय-सारणी एवं गतिविधियाँ",
        "questions": "संबद्ध अभ्यास प्रश्न",
        "notes": "शिक्षक टिप्पणियाँ",
    },
    "gu": {
        "kicker": "LEARNLENS AI  |  શિક્ષણ યોજના",
        "objective": "શીખવાનો ઉદ્દેશ",
        "gap": "ઓળખાયેલ શીખવાની ખામી",
        "prior": "જરૂરી પૂર્વ જ્ઞાન",
        "explanation": "શિક્ષણ સમજૂતી",
        "activity": "વર્ગ પ્રવૃત્તિ",
        "guided": "માર્ગદર્શિત મહાવરો",
        "independent": "સ્વતંત્ર મહાવરો",
        "outcome": "અપેક્ષિત અધ્યયન નિષ્પત્તિ",
        "followup": "અનુવર્તી પ્રવૃત્તિ",
        "steps": "પાઠ સમયપત્રક અને પ્રવૃત્તિઓ",
        "questions": "જોડાયેલ મહાવરા પ્રશ્નો",
        "notes": "શિક્ષક નોંધો",
    },
}


def render_teaching_plan_pdf(
    plan: TeachingPlanResponse,
    linked_questions: list[AssessmentQuestion],
) -> bytes:
    reg, bold = register_learnlens_fonts()
    shaping = 1 if is_shaping_available() else 0
    base = getSampleStyleSheet()
    lbl = _LABELS.get(plan.language, _LABELS["en"])

    st_kicker = ParagraphStyle("tp_kicker", parent=base["Normal"], fontName=bold, fontSize=8, leading=11.5, textColor=colors.HexColor("#333333"), shaping=shaping)
    st_title = ParagraphStyle("tp_title", parent=base["Normal"], fontName=bold, fontSize=14.5, leading=21, textColor=colors.black, shaping=shaping)
    st_sub = ParagraphStyle("tp_sub", parent=base["Normal"], fontName=reg, fontSize=8.8, leading=13, textColor=colors.HexColor("#333333"), shaping=shaping)
    st_head = ParagraphStyle("tp_head", parent=base["Normal"], fontName=bold, fontSize=8.5, leading=12, textColor=colors.black, shaping=shaping)
    st_body = ParagraphStyle("tp_body", parent=base["Normal"], fontName=reg, fontSize=8.5, leading=13, textColor=colors.black, shaping=shaping)

    usable_w = A4[0] - 32 * mm
    ver_badge = "Verified Curriculum" if plan.syllabus_verified else "Draft / Unverified Curriculum"
    sec = plan.sections or {}

    story: list = [
        make_paragraph(lbl["kicker"], st_kicker, bold=True),
        Spacer(1, 1.5 * mm),
        make_paragraph(plan.title, st_title, bold=True),
        make_paragraph(
            f"{plan.class_name} • {plan.subject} • {plan.topic_name} • {plan.duration_minutes} min • "
            f"{plan.mode.title()} • {plan.difficulty.replace('_', ' ').title()} • {ver_badge}",
            st_sub,
        ),
        Spacer(1, 4 * mm),
    ]

    meta_rows = [
        [make_paragraph(lbl["objective"], st_head, bold=True), make_paragraph(str(sec.get("learning_objective", "")), st_body)],
        [make_paragraph(lbl["gap"], st_head, bold=True), make_paragraph(str(sec.get("identified_learning_gap", "")), st_body)],
        [make_paragraph(lbl["prior"], st_head, bold=True), make_paragraph(str(sec.get("prior_knowledge", "")), st_body)],
        [make_paragraph(lbl["explanation"], st_head, bold=True), make_paragraph(str(sec.get("teaching_explanation", "")), st_body)],
        [make_paragraph(lbl["activity"], st_head, bold=True), make_paragraph(str(sec.get("classroom_activity", "")), st_body)],
        [make_paragraph(lbl["guided"], st_head, bold=True), make_paragraph(str(sec.get("guided_practice", "")), st_body)],
        [make_paragraph(lbl["independent"], st_head, bold=True), make_paragraph(str(sec.get("independent_practice", "")), st_body)],
        [make_paragraph(lbl["outcome"], st_head, bold=True), make_paragraph(str(sec.get("expected_outcome", "")), st_body)],
        [make_paragraph(lbl["followup"], st_head, bold=True), make_paragraph(str(sec.get("follow_up_activity", "")), st_body)],
    ]
    sec_table = Table(meta_rows, colWidths=[44 * mm, usable_w - 44 * mm])
    sec_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#F2F5ED")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#555555")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(sec_table)

    if plan.items:
        story.extend([Spacer(1, 5 * mm), make_paragraph(lbl["steps"], st_head, bold=True), Spacer(1, 1.5 * mm)])
        step_rows = [[Paragraph("#", st_head), Paragraph("Step", st_head), Paragraph("Min", st_head), Paragraph("Done", st_head)]]
        for it in plan.items:
            step_rows.append([
                Paragraph(str(it.step_order), st_body),
                make_rich_paragraph([it.title, it.description], st_body),
                Paragraph(str(it.minutes), st_body),
                Paragraph("Yes" if it.is_completed else "No", st_body),
            ])
        st_tbl = Table(step_rows, colWidths=[10 * mm, usable_w - 38 * mm, 14 * mm, 14 * mm], repeatRows=1)
        st_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAEAEA")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#555555")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.append(st_tbl)

    if linked_questions:
        story.extend([Spacer(1, 5 * mm), make_paragraph(lbl["questions"], st_head, bold=True), Spacer(1, 1.5 * mm)])
        for q in linked_questions[:15]:
            opts = "   ".join(f"{k}) {v}" for k, v in (q.options or {}).items())
            story.append(make_rich_paragraph([f"Q{q.question_order}. {q.question_text}", opts] if opts else [f"Q{q.question_order}. {q.question_text}"], st_body))
            story.append(Spacer(1, 2 * mm))

    if plan.teacher_notes:
        story.extend([Spacer(1, 4 * mm), make_paragraph(lbl["notes"], st_head, bold=True), make_paragraph(plan.teacher_notes, st_body)])

    if sec.get("curriculum_verification_note"):
        story.extend([Spacer(1, 3 * mm), make_paragraph(str(sec["curriculum_verification_note"]), st_sub)])

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=f"{plan.title}")
    doc.build(story)
    return buf.getvalue()
