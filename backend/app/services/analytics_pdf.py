"""Multilingual PDF report generators for Student Progress, Class Performance & Assessment Analysis."""

from __future__ import annotations

from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.schemas.analytics import (
    AssessmentAnalyticsResponse,
    ClassAnalyticsResponse,
    StudentProgressResponse,
)
from app.services.unicode_pdf import (
    is_shaping_available,
    make_paragraph,
    make_rich_paragraph,
    register_learnlens_fonts,
)


def _styles() -> dict[str, ParagraphStyle]:
    reg, bold = register_learnlens_fonts()
    shaping = 1 if is_shaping_available() else 0
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle("an_brand", parent=base["Normal"], fontName=bold, fontSize=8, leading=11, textColor=colors.HexColor("#333333"), shaping=0),
        "title": ParagraphStyle("an_title", parent=base["Normal"], fontName=bold, fontSize=14, leading=20, textColor=colors.black, shaping=shaping),
        "sub": ParagraphStyle("an_sub", parent=base["Normal"], fontName=reg, fontSize=9, leading=13, textColor=colors.HexColor("#333333"), shaping=shaping),
        "section": ParagraphStyle("an_sec", parent=base["Normal"], fontName=bold, fontSize=10.5, leading=15, textColor=colors.black, shaping=shaping),
        "head": ParagraphStyle("an_head", parent=base["Normal"], fontName=bold, fontSize=8, leading=11, textColor=colors.black, shaping=0),
        "cell": ParagraphStyle("an_cell", parent=base["Normal"], fontName=reg, fontSize=8, leading=11.5, textColor=colors.black, shaping=shaping),
    }


def _styled_table(rows: list[list], col_widths: list[float], header_bg: str = "#EAEAEA") -> Table:
    t = Table(rows, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_bg)),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#444444")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


def _fmt_pct(v: float | None) -> str:
    return "—" if v is None else f"{v:.1f}%"


def render_student_progress_pdf(data: StudentProgressResponse) -> bytes:
    st = _styles()
    w = A4[0] - 32 * mm
    story = [
        Paragraph("LEARNLENS AI  |  STUDENT PROGRESS REPORT", st["brand"]),
        Spacer(1, 1.5 * mm),
        make_paragraph(f"{data.student_name} (Roll {data.roll_number})", st["title"], bold=True),
        make_paragraph(f"{data.class_name} • Confirmed evaluations: {data.confirmed_assessments} • Pending scans excluded: {data.pending_scans}", st["sub"]),
        Spacer(1, 4 * mm),
        _styled_table(
            [[
                make_rich_paragraph(["Average", _fmt_pct(data.average_pct)], st["head"], bold=True),
                make_rich_paragraph(["Highest", _fmt_pct(data.highest_pct)], st["head"], bold=True),
                make_rich_paragraph(["Lowest", _fmt_pct(data.lowest_pct)], st["head"], bold=True),
                make_rich_paragraph(["Correct", str(data.response_distribution.correct_count)], st["head"], bold=True),
                make_rich_paragraph(["Incorrect", str(data.response_distribution.incorrect_count)], st["head"], bold=True),
                make_rich_paragraph(["Blank", str(data.response_distribution.blank_count)], st["head"], bold=True),
            ]],
            [w / 6.0] * 6,
            header_bg="#F2F5ED",
        ),
        Spacer(1, 4 * mm),
        make_paragraph("Assessment History (Confirmed OMR Evaluations Only)", st["section"], bold=True),
        Spacer(1, 1.5 * mm),
    ]
    if data.history:
        rows = [[Paragraph("Assessment", st["head"]), Paragraph("Subject", st["head"]), Paragraph("Score", st["head"]), Paragraph("%", st["head"]), Paragraph("Date", st["head"])]]
        for h in data.history:
            rows.append([
                make_paragraph(h.assessment_title, st["cell"]),
                make_paragraph(h.subject, st["cell"]),
                Paragraph(f"{h.total_marks}/{h.max_marks}", st["cell"]),
                Paragraph(f"{h.percentage:.1f}%", st["cell"]),
                Paragraph(h.confirmed_at.strftime("%Y-%m-%d"), st["cell"]),
            ])
        story.append(_styled_table(rows, [w - 86 * mm, 28 * mm, 18 * mm, 16 * mm, 24 * mm]))
    else:
        story.append(make_paragraph("No confirmed evaluations recorded yet.", st["cell"]))

    if data.topic_performance:
        story.extend([Spacer(1, 4 * mm), make_paragraph("Topic-wise MCQ Accuracy", st["section"], bold=True), Spacer(1, 1.5 * mm)])
        trows = [[Paragraph("Topic / Skill", st["head"]), Paragraph("Responses", st["head"]), Paragraph("Accuracy", st["head"]), Paragraph("Sample", st["head"])]]
        for t in data.topic_performance:
            trows.append([
                make_paragraph(t.topic_name, st["cell"]),
                Paragraph(str(t.evaluated_responses), st["cell"]),
                Paragraph(_fmt_pct(t.accuracy_pct), st["cell"]),
                make_paragraph("Sufficient" if t.sufficient_sample else "Small sample", st["cell"]),
            ])
        story.append(_styled_table(trows, [w - 72 * mm, 20 * mm, 20 * mm, 32 * mm]))

    story.extend([Spacer(1, 4 * mm), make_paragraph(data.sample_note, st["cell"])])
    if data.response_distribution.skipped_non_mcq_count > 0:
        story.append(make_paragraph(f"Skipped non-MCQ items (graded separately, never counted as incorrect): {data.response_distribution.skipped_non_mcq_count}", st["cell"]))

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=f"{data.student_name} — Progress Report")
    doc.build(story)
    return buf.getvalue()


def render_class_analytics_pdf(data: ClassAnalyticsResponse) -> bytes:
    st = _styles()
    w = A4[0] - 32 * mm
    s = data.summary
    story = [
        Paragraph("LEARNLENS AI  |  CLASSROOM PERFORMANCE REPORT", st["brand"]),
        Spacer(1, 1.5 * mm),
        make_paragraph(s.class_name, st["title"], bold=True),
        make_paragraph(f"Students: {s.total_students} • Participating: {s.participating_students} • Confirmed sheets: {s.confirmed_evaluations} • Pending excluded: {s.pending_scans}", st["sub"]),
        Spacer(1, 4 * mm),
        _styled_table(
            [[
                make_rich_paragraph(["Average", _fmt_pct(s.average_pct)], st["head"], bold=True),
                make_rich_paragraph(["Highest", _fmt_pct(s.highest_pct)], st["head"], bold=True),
                make_rich_paragraph(["Lowest", _fmt_pct(s.lowest_pct)], st["head"], bold=True),
                make_rich_paragraph(["Completion", f"{s.completion_pct:.1f}%"], st["head"], bold=True),
                make_rich_paragraph(["Correct", str(s.response_distribution.correct_count)], st["head"], bold=True),
                make_rich_paragraph(["Incorrect", str(s.response_distribution.incorrect_count)], st["head"], bold=True),
            ]],
            [w / 6.0] * 6,
            header_bg="#F2F5ED",
        ),
        Spacer(1, 4 * mm),
        make_paragraph("Student Performance Summary", st["section"], bold=True),
        Spacer(1, 1.5 * mm),
    ]
    rows = [[Paragraph("Roll", st["head"]), Paragraph("Student", st["head"]), Paragraph("Evaluated", st["head"]), Paragraph("Average", st["head"]), Paragraph("Latest", st["head"]), Paragraph("Trend", st["head"])]]
    for row in data.student_summaries:
        rows.append([
            Paragraph(row.roll_number, st["cell"]),
            make_paragraph(row.student_name, st["cell"]),
            Paragraph(str(row.confirmed_assessments), st["cell"]),
            Paragraph(_fmt_pct(row.average_pct), st["cell"]),
            Paragraph(_fmt_pct(row.latest_pct), st["cell"]),
            Paragraph(row.trend_status.replace("_", " ").title(), st["cell"]),
        ])
    story.append(_styled_table(rows, [14 * mm, w - 92 * mm, 18 * mm, 18 * mm, 18 * mm, 24 * mm]))

    if data.topic_performance:
        story.extend([Spacer(1, 4 * mm), make_paragraph("Topic-wise Performance", st["section"], bold=True), Spacer(1, 1.5 * mm)])
        trows = [[Paragraph("Topic / Skill", st["head"]), Paragraph("Responses", st["head"]), Paragraph("Accuracy", st["head"]), Paragraph("Verified", st["head"])]]
        for t in data.topic_performance:
            trows.append([
                make_paragraph(t.topic_name, st["cell"]),
                Paragraph(str(t.evaluated_responses), st["cell"]),
                Paragraph(_fmt_pct(t.accuracy_pct), st["cell"]),
                Paragraph("Yes" if t.syllabus_verified else "No", st["cell"]),
            ])
        story.append(_styled_table(trows, [w - 60 * mm, 20 * mm, 20 * mm, 20 * mm]))

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=f"{s.class_name} — Performance Report")
    doc.build(story)
    return buf.getvalue()


def render_assessment_analytics_pdf(data: AssessmentAnalyticsResponse) -> bytes:
    st = _styles()
    w = A4[0] - 32 * mm
    story = [
        Paragraph("LEARNLENS AI  |  ASSESSMENT ANALYSIS REPORT", st["brand"]),
        Spacer(1, 1.5 * mm),
        make_paragraph(data.title, st["title"], bold=True),
        make_paragraph(f"{data.class_name} • {data.subject} • Participating: {data.participating_students}/{data.total_students} • Pending excluded: {data.pending_scans}", st["sub"]),
        Spacer(1, 4 * mm),
        _styled_table(
            [[
                make_rich_paragraph(["Average", _fmt_pct(data.average_pct)], st["head"], bold=True),
                make_rich_paragraph(["Highest", _fmt_pct(data.highest_pct)], st["head"], bold=True),
                make_rich_paragraph(["Lowest", _fmt_pct(data.lowest_pct)], st["head"], bold=True),
                make_rich_paragraph(["Completion", f"{data.completion_pct:.1f}%"], st["head"], bold=True),
                make_rich_paragraph(["MCQs", str(data.eligible_mcq_count)], st["head"], bold=True),
                make_rich_paragraph(["Skipped", str(data.skipped_non_mcq_count)], st["head"], bold=True),
            ]],
            [w / 6.0] * 6,
            header_bg="#F2F5ED",
        ),
        Spacer(1, 4 * mm),
        make_paragraph("Question-wise Performance", st["section"], bold=True),
        Spacer(1, 1.5 * mm),
    ]
    if data.question_performance:
        rows = [[Paragraph("Q#", st["head"]), Paragraph("Skill", st["head"]), Paragraph("Key", st["head"]), Paragraph("Correct %", st["head"]), Paragraph("Wrong %", st["head"]), Paragraph("Blank %", st["head"])]]
        for q in data.question_performance:
            rows.append([
                Paragraph(f"Q{q.question_order}", st["cell"]),
                make_paragraph(q.skill, st["cell"]),
                Paragraph(q.correct_option, st["cell"]),
                Paragraph(f"{q.correct_pct:.1f}%", st["cell"]),
                Paragraph(f"{q.incorrect_pct:.1f}%", st["cell"]),
                Paragraph(f"{q.blank_pct:.1f}%", st["cell"]),
            ])
        story.append(_styled_table(rows, [12 * mm, w - 82 * mm, 13 * mm, 19 * mm, 19 * mm, 19 * mm]))
    else:
        story.append(make_paragraph("No confirmed evaluations recorded for this assessment yet.", st["cell"]))

    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm, topMargin=14 * mm, bottomMargin=16 * mm, title=f"{data.title} — Assessment Analysis")
    doc.build(story)
    return buf.getvalue()
