"""High-contrast A4 OMR Answer Sheet PDF and multilingual Evaluation Report PDF."""

from __future__ import annotations

from io import BytesIO
from typing import Any

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.omr_scan import OmrScan
from app.models.student import Student
from app.models.worksheet_issuance import WorksheetIssuance
from app.services.omr.layout import (
    BUBBLE_RADIUS_MM,
    BUBBLE_STROKE_MM,
    COL_X_START_MM,
    FIDUCIAL_CENTERS_MM,
    FIDUCIAL_SIZE_MM,
    GRID_TOP_FIRST_ROW_Y_MM,
    LABEL_TO_BUBBLE_A_MM,
    LAYOUT_VERSION,
    MAX_OMR_QUESTIONS,
    MAX_ROWS_PER_COL,
    OPTION_KEYS,
    PAGE_HEIGHT_MM,
    PAGE_WIDTH_MM,
    QR_LEFT_MM,
    QR_SIZE_MM,
    QR_TOP_MM,
    BUBBLE_SPACING_X_MM,
    bubble_center_mm,
    mm_to_reportlab_pt,
    question_label_anchor_mm,
)
from app.services.unicode_pdf import (
    is_shaping_available,
    make_paragraph,
    make_rich_paragraph,
    register_learnlens_fonts,
)


def is_eligible_omr_mcq(question: AssessmentQuestion) -> bool:
    """Return True if a question is a single-answer 4-option MCQ supported on the OMR sheet."""
    qtype = (question.question_type or "mcq_single").strip().lower()
    if qtype not in ("mcq_single", "mcq", "multiple_choice"):
        return False
    opts = question.options or {}
    return all(k in opts for k in OPTION_KEYS) and (question.correct_option in OPTION_KEYS)


def _build_qr_image_reader(qr_token: str) -> ImageReader:
    """Create a high-durability (EC Level H) crisp monochrome QR image for the opaque token."""
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_H,
        box_size=10,
        border=2,
    )
    qr.add_data(qr_token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return ImageReader(buf)


def _draw_wrapped_unicode(
    c: pdf_canvas.Canvas,
    text: str,
    x_mm: float,
    top_y_mm: float,
    width_mm: float,
    max_height_mm: float,
    style: ParagraphStyle,
    *,
    bold: bool = False,
) -> float:
    """Draw a Unicode-shaped paragraph anchored at (x_mm, top_y_mm) and return rendered height (mm)."""
    para = make_paragraph(text, style, bold=bold)
    w_pt = width_mm * mm
    h_pt = max_height_mm * mm
    _, actual_h = para.wrapOn(c, w_pt, h_pt)
    x_pt, y_top_pt = mm_to_reportlab_pt(x_mm, top_y_mm)
    para.drawOn(c, x_pt, y_top_pt - actual_h)
    return actual_h / mm


def _draw_omr_page(
    c: pdf_canvas.Canvas,
    assessment: Assessment,
    student: Student,
    issuance: WorksheetIssuance,
    eligible_questions: list[AssessmentQuestion],
    skipped_orders: list[int],
    curriculum_label: str,
) -> None:
    reg_font, bold_font = register_learnlens_fonts()
    shaping = 1 if is_shaping_available() else 0
    base = getSampleStyleSheet()

    st_brand = ParagraphStyle("omr_brand", parent=base["Normal"], fontName=bold_font, fontSize=7.5, leading=10, textColor=colors.HexColor("#222222"), shaping=0)
    st_title = ParagraphStyle("omr_title", parent=base["Normal"], fontName=bold_font, fontSize=13, leading=18.5, textColor=colors.black, shaping=shaping)
    st_sub = ParagraphStyle("omr_sub", parent=base["Normal"], fontName=reg_font, fontSize=8.5, leading=12.5, textColor=colors.HexColor("#222222"), shaping=shaping)
    st_meta = ParagraphStyle("omr_meta", parent=base["Normal"], fontName=reg_font, fontSize=9, leading=13, textColor=colors.black, shaping=shaping)
    st_inst = ParagraphStyle("omr_inst", parent=base["Normal"], fontName=reg_font, fontSize=7.5, leading=10.5, textColor=colors.HexColor("#222222"), shaping=shaping)

    # 1. Pure white background + 4 solid black corner fiducials (exact 8 mm x 8 mm)
    half_fid = FIDUCIAL_SIZE_MM / 2.0
    c.setFillColor(colors.black)
    for cx_mm, cy_mm in FIDUCIAL_CENTERS_MM.values():
        x_pt, y_pt = mm_to_reportlab_pt(cx_mm - half_fid, cy_mm + half_fid)
        c.rect(x_pt, y_pt, FIDUCIAL_SIZE_MM * mm, FIDUCIAL_SIZE_MM * mm, fill=1, stroke=0)

    # 2. Header text (left) & high-durability opaque QR code (top-right)
    _draw_wrapped_unicode(c, "LEARNLENS AI  |  OMR ANSWER SHEET", 24, 23, 126, 5, st_brand, bold=True)
    title_h = _draw_wrapped_unicode(c, assessment.title, 24, 27.5, 126, 15, st_title, bold=True)
    sub_y = min(43.0, 28.5 + title_h)
    _draw_wrapped_unicode(
        c,
        f"{assessment.classroom.display_name} ({assessment.classroom.academic_year}) • {assessment.subject}",
        24, sub_y, 126, 9, st_sub,
    )
    _draw_wrapped_unicode(c, curriculum_label, 24, sub_y + 5.2, 126, 6, st_inst)

    # Student box
    bx_pt, by_pt = mm_to_reportlab_pt(24, 59)
    c.setStrokeColor(colors.black)
    c.setLineWidth(0.75)
    c.rect(bx_pt, by_pt, 126 * mm, 10.5 * mm, fill=0, stroke=1)
    div_x_pt, _ = mm_to_reportlab_pt(116, 59)
    c.line(div_x_pt, by_pt, div_x_pt, by_pt + 10.5 * mm)
    _draw_wrapped_unicode(c, f"Student: {student.name}", 26, 51.4, 88, 8.5, st_meta)
    _draw_wrapped_unicode(c, f"Roll: {student.roll_number}", 118, 51.4, 30, 8.5, st_meta, bold=True)

    # Opaque QR code in exact top-right slot
    qr_reader = _build_qr_image_reader(issuance.qr_token)
    qr_x_pt, qr_y_pt = mm_to_reportlab_pt(QR_LEFT_MM, QR_TOP_MM + QR_SIZE_MM)
    c.drawImage(qr_reader, qr_x_pt, qr_y_pt, width=QR_SIZE_MM * mm, height=QR_SIZE_MM * mm)
    c.setFillColor(colors.HexColor("#333333"))
    c.setFont(reg_font, 6.2)
    ref_x_pt, ref_y_pt = mm_to_reportlab_pt(QR_LEFT_MM + QR_SIZE_MM / 2.0, QR_TOP_MM + QR_SIZE_MM + 3.4)
    c.drawCentredString(ref_x_pt, ref_y_pt, f"Ref: {issuance.qr_token[:10]}")

    # Horizontal header divider
    dx0, dy = mm_to_reportlab_pt(24, 63.0)
    dx1, _ = mm_to_reportlab_pt(186, 63.0)
    c.setStrokeColor(colors.black)
    c.setLineWidth(1.0)
    c.line(dx0, dy, dx1, dy)

    # Instructions + filled example bubble
    inst_text = (
        "INSTRUCTIONS: Use a dark pencil or black/blue pen. Shade ONE circle completely per question. "
        "Erase cleanly to change an answer. Do NOT fold, staple, or mark the four black corner squares."
    )
    _draw_wrapped_unicode(c, inst_text, 24, 65.0, 140, 10, st_inst)
    # Example filled bubble on right
    ex_x, ex_y = mm_to_reportlab_pt(171, 69.2)
    c.setFillColor(colors.black)
    c.circle(ex_x, ex_y, BUBBLE_RADIUS_MM * mm, fill=1, stroke=0)
    c.setFont(bold_font, 6.5)
    c.drawString(ex_x + 4 * mm, ex_y - 2, "Correct")

    # 3. Column headers for Bubble Grid
    c.setFillColor(colors.black)
    c.setFont(bold_font, 7.5)
    num_cols = 2 if len(eligible_questions) > MAX_ROWS_PER_COL else 1
    for col_idx in range(num_cols):
        qx_mm = COL_X_START_MM[col_idx]
        hx_pt, hy_pt = mm_to_reportlab_pt(qx_mm, GRID_TOP_FIRST_ROW_Y_MM - 5.5)
        c.drawString(hx_pt, hy_pt, "Q#")
        for opt_idx, opt_key in enumerate(OPTION_KEYS):
            bx_mm = qx_mm + LABEL_TO_BUBBLE_A_MM + opt_idx * BUBBLE_SPACING_X_MM
            cx_pt, cy_pt = mm_to_reportlab_pt(bx_mm, GRID_TOP_FIRST_ROW_Y_MM - 5.5)
            c.drawCentredString(cx_pt, cy_pt, opt_key)
        # Subtle divider under header
        lx0, ly = mm_to_reportlab_pt(qx_mm, GRID_TOP_FIRST_ROW_Y_MM - 3.6)
        lx1, _ = mm_to_reportlab_pt(qx_mm + LABEL_TO_BUBBLE_A_MM + 3 * BUBBLE_SPACING_X_MM + 6.0, GRID_TOP_FIRST_ROW_Y_MM - 3.6)
        c.setLineWidth(0.5)
        c.setStrokeColor(colors.HexColor("#555555"))
        c.line(lx0, ly, lx1, ly)

    # 4. Exact bubble grid (single-source-of-truth coordinates from layout.py!)
    stroke_pt = BUBBLE_STROKE_MM * mm
    radius_pt = BUBBLE_RADIUS_MM * mm
    for slot_idx, q in enumerate(eligible_questions):
        lx_mm, ly_mm = question_label_anchor_mm(slot_idx)
        lx_pt, ly_pt = mm_to_reportlab_pt(lx_mm, ly_mm)
        c.setFillColor(colors.black)
        c.setFont(bold_font, 8.5)
        c.drawString(lx_pt, ly_pt - 2.8, f"Q{q.question_order}.")

        for opt_idx, opt_key in enumerate(OPTION_KEYS):
            bx_mm, by_mm = bubble_center_mm(slot_idx, opt_idx)
            cx_pt, cy_pt = mm_to_reportlab_pt(bx_mm, by_mm)
            # Crisp white interior + solid black circle border
            c.setFillColor(colors.white)
            c.setStrokeColor(colors.black)
            c.setLineWidth(stroke_pt)
            c.circle(cx_pt, cy_pt, radius_pt, fill=1, stroke=1)
            # Subtle very light-gray letter guide (never triggers mark threshold even on blank scans!)
            c.setFillColor(colors.HexColor("#D4D4D4"))
            c.setFont(bold_font, 5.6)
            c.drawCentredString(cx_pt, cy_pt - 1.9, opt_key)

    # 5. Notice for skipped non-MCQ questions (short_answer / numeric)
    if skipped_orders:
        skipped_str = ", ".join(f"Q{n}" for n in skipped_orders[:20])
        if len(skipped_orders) > 20:
            skipped_str += f" (+{len(skipped_orders) - 20} more)"
        note = f"Note: {skipped_str} are non-MCQ questions. Write answers on the question paper for manual teacher grading."
        _draw_wrapped_unicode(c, note, 24, 270.0, 162, 8, st_inst)

    # 6. Footer inside safe zone (clear of bottom black corner squares)
    c.setFillColor(colors.HexColor("#555555"))
    c.setFont(reg_font, 7)
    fx_left, fy = mm_to_reportlab_pt(28, 283.5)
    fx_right, _ = mm_to_reportlab_pt(182, 283.5)
    c.drawString(fx_left, fy, f"LearnLens AI • OMR Sheet {LAYOUT_VERSION} • Single-Answer MCQs Only ({len(eligible_questions)} items)")
    c.drawRightString(fx_right, fy, "Keep all 4 corner squares visible")


def render_omr_answer_sheet_pdf(
    assessment: Assessment,
    students: list[Student],
    issuances_by_student_id: dict[str, WorksheetIssuance],
    questions: list[AssessmentQuestion],
    curriculum_label: str,
) -> bytes:
    """Render one or more student A4 OMR response sheets as a single high-contrast PDF."""
    eligible = [q for q in questions if is_eligible_omr_mcq(q)][:MAX_OMR_QUESTIONS]
    skipped_orders = [q.question_order for q in questions if not is_eligible_omr_mcq(q)]

    buf = BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=(PAGE_WIDTH_MM * mm, PAGE_HEIGHT_MM * mm))
    c.setTitle(f"{assessment.title} — OMR Answer Sheet")
    for idx, student in enumerate(students):
        if idx > 0:
            c.showPage()
        issuance = issuances_by_student_id[student.id]
        _draw_omr_page(c, assessment, student, issuance, eligible, skipped_orders, curriculum_label)
    c.save()
    return buf.getvalue()


def render_evaluation_report_pdf(
    scan: OmrScan,
    assessment: Assessment,
    student: Student,
    issuance: WorksheetIssuance,
) -> bytes:
    """Render a printable multilingual Evaluation Report PDF for a scanned OMR sheet."""
    reg_font, bold_font = register_learnlens_fonts()
    shaping = 1 if is_shaping_available() else 0
    base = getSampleStyleSheet()

    st_brand = ParagraphStyle("rep_brand", parent=base["Normal"], fontName=bold_font, fontSize=8, leading=11, textColor=colors.HexColor("#333333"), shaping=0)
    st_title = ParagraphStyle("rep_title", parent=base["Normal"], fontName=bold_font, fontSize=14, leading=20, textColor=colors.black, shaping=shaping)
    st_sub = ParagraphStyle("rep_sub", parent=base["Normal"], fontName=reg_font, fontSize=9, leading=13, textColor=colors.HexColor("#333333"), shaping=shaping)
    st_cell = ParagraphStyle("rep_cell", parent=base["Normal"], fontName=reg_font, fontSize=8, leading=11.5, textColor=colors.black, shaping=shaping)
    st_head = ParagraphStyle("rep_head", parent=base["Normal"], fontName=bold_font, fontSize=8, leading=11, textColor=colors.black, shaping=0)

    ev: dict[str, Any] = scan.evaluation or {}
    story: list = [
        Paragraph("LEARNLENS AI  |  OMR EVALUATION REPORT", st_brand),
        Spacer(1, 1.5 * mm),
        make_paragraph(assessment.title, st_title, bold=True),
        make_paragraph(
            f"Student: {student.name} (Roll {student.roll_number}) • {assessment.classroom.display_name} • Sheet Ref: {issuance.qr_token[:10]}",
            st_sub,
        ),
        make_paragraph(
            f"Status: {scan.status.replace('_', ' ').title()}"
            + (f" • Confirmed: {scan.confirmed_at.strftime('%Y-%m-%d %H:%M UTC')}" if scan.confirmed_at else ""),
            st_cell,
        ),
        Spacer(1, 4 * mm),
    ]

    # Summary bar
    usable_w = A4[0] - 32 * mm
    summary_table = Table(
        [
            [
                make_rich_paragraph(["Score", f"{ev.get('total_marks', 0)} / {ev.get('max_marks', 0)}"], st_head, bold=True),
                make_rich_paragraph(["Percentage", f"{ev.get('percentage', 0)}%"], st_head, bold=True),
                make_rich_paragraph(["Correct", str(ev.get('correct_count', 0))], st_head, bold=True),
                make_rich_paragraph(["Incorrect", str(ev.get('incorrect_count', 0))], st_head, bold=True),
                make_rich_paragraph(["Blank", str(ev.get('blank_count', 0))], st_head, bold=True),
                make_rich_paragraph(["Review Pending", str(ev.get('review_pending_count', 0))], st_head, bold=True),
            ]
        ],
        colWidths=[usable_w / 6.0] * 6,
    )
    summary_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F2F5ED")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#666666")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 6),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ])
    )
    story.append(summary_table)
    story.append(Spacer(1, 5 * mm))

    rows = [
        [
            Paragraph("Q#", st_head),
            Paragraph("Skill", st_head),
            Paragraph("Detected", st_head),
            Paragraph("Final", st_head),
            Paragraph("Key", st_head),
            Paragraph("Conf.", st_head),
            Paragraph("Result", st_head),
        ]
    ]
    det_by_q = {d.get("question_id"): d for d in (scan.detections or [])}
    for qr in ev.get("question_results", []):
        d = det_by_q.get(qr.get("question_id"), {})
        detected_lbl = d.get("detected_option") or ("Multi" if d.get("status") == "multiple_marked" else "Blank")
        final_opt = qr.get("final_option") or "Blank"
        if d.get("teacher_corrected"):
            final_opt = f"{final_opt} *"
        rows.append([
            Paragraph(str(qr.get("question_order", "")), st_cell),
            make_paragraph(str(qr.get("skill", "")), st_cell),
            Paragraph(detected_lbl, st_cell),
            Paragraph(final_opt, st_cell),
            Paragraph(str(qr.get("correct_option", "")), st_cell),
            Paragraph(f"{int(round(float(d.get('confidence', 0)) * 100))}%", st_cell),
            Paragraph(str(qr.get("outcome", "")).replace("_", " ").title(), st_cell),
        ])

    table = Table(
        rows,
        colWidths=[10 * mm, usable_w - 110 * mm, 20 * mm, 18 * mm, 14 * mm, 16 * mm, 32 * mm],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAEAEA")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ])
    )
    story.append(table)
    story.append(Spacer(1, 3 * mm))
    story.append(make_paragraph("* Corrected manually by teacher. Non-MCQ questions (if any) are graded separately.", st_cell))

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{assessment.title} — Evaluation Report",
    )
    doc.build(story)
    return buf.getvalue()
