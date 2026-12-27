"""Printable PDF worksheet & teacher answer-key generator with opaque QR tokens."""

from __future__ import annotations

from io import BytesIO
from xml.sax.saxutils import escape

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdf_canvas
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.student import Student
from app.models.worksheet_issuance import WorksheetIssuance
from app.schemas.question import WorksheetIssuanceResponse
from app.services.assessment_service import get_assessment_or_raise
from app.services.question_service import list_questions


def _safe_text(value: str | None) -> str:
    return escape((value or "").strip())


def _build_qr_buffer(qr_token: str) -> BytesIO:
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=2,
    )
    qr.add_data(qr_token)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    buffer.seek(0)
    return buffer


class _NumberedCanvas(pdf_canvas.Canvas):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._saved_page_states: list[dict] = []

    def showPage(self) -> None:
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self) -> None:
        total_pages = len(self._saved_page_states)
        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.setFont("Helvetica", 8)
            self.setFillColor(colors.HexColor("#555555"))
            self.drawString(16 * mm, 10 * mm, "LearnLens AI • Printed Worksheet")
            self.drawRightString(
                A4[0] - 16 * mm,
                10 * mm,
                f"Page {self._pageNumber} of {total_pages}",
            )
            super().showPage()
        super().save()


def list_issuances(db: Session, assessment_id: str) -> list[WorksheetIssuanceResponse]:
    get_assessment_or_raise(db, assessment_id)
    rows = db.execute(
        select(WorksheetIssuance, Student)
        .join(Student, WorksheetIssuance.student_id == Student.id)
        .where(WorksheetIssuance.assessment_id == assessment_id)
        .order_by(Student.roll_number.asc(), Student.name.asc())
    ).all()
    return [
        WorksheetIssuanceResponse(
            id=iss.id,
            assessment_id=iss.assessment_id,
            student_id=iss.student_id,
            student_name=stu.name,
            roll_number=stu.roll_number,
            qr_token=iss.qr_token,
            status=iss.status,
            issued_at=iss.issued_at,
        )
        for iss, stu in rows
    ]


def issue_worksheets_for_class(
    db: Session, assessment_id: str
) -> tuple[Assessment, int, list[WorksheetIssuanceResponse]]:
    assessment = get_assessment_or_raise(db, assessment_id)
    if assessment.status not in {"approved", "ready_to_print", "scanning", "completed"}:
        raise ValidationAppError(
            "Please approve this assessment before issuing printable student worksheets."
        )
    questions = list_questions(db, assessment_id)
    if not questions:
        raise ValidationAppError(
            "This assessment has no questions yet. Generate and approve questions first."
        )
    students = list(
        db.scalars(
            select(Student)
            .where(Student.class_id == assessment.class_id)
            .order_by(Student.roll_number.asc(), Student.name.asc())
        ).all()
    )
    if not students:
        raise ValidationAppError(
            "Add at least one student to this class before issuing student worksheets."
        )
    existing_map = {
        row.student_id: row
        for row in db.scalars(
            select(WorksheetIssuance).where(
                WorksheetIssuance.assessment_id == assessment_id
            )
        ).all()
    }
    issued_new = 0
    for student in students:
        if student.id not in existing_map:
            db.add(
                WorksheetIssuance(
                    assessment_id=assessment_id,
                    student_id=student.id,
                    status="issued",
                )
            )
            issued_new += 1

    if assessment.status == "approved":
        assessment.status = "ready_to_print"

    db.commit()
    db.refresh(assessment)
    return assessment, issued_new, list_issuances(db, assessment_id)


def _get_or_create_issuance(
    db: Session, assessment: Assessment, student: Student
) -> WorksheetIssuance:
    existing = db.scalar(
        select(WorksheetIssuance).where(
            WorksheetIssuance.assessment_id == assessment.id,
            WorksheetIssuance.student_id == student.id,
        )
    )
    if existing:
        return existing
    issuance = WorksheetIssuance(
        assessment_id=assessment.id,
        student_id=student.id,
        status="issued",
    )
    db.add(issuance)
    db.flush()
    return issuance


def _build_pdf_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "brand": ParagraphStyle("brand", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=8, textColor=colors.HexColor("#333333")),
        "title": ParagraphStyle("title", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=16, leading=19, textColor=colors.black, spaceAfter=2),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, textColor=colors.HexColor("#333333")),
        "qr_caption": ParagraphStyle("qr_caption", parent=base["Normal"], fontName="Helvetica", fontSize=6.5, alignment=1, textColor=colors.HexColor("#444444")),
        "meta": ParagraphStyle("meta", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, textColor=colors.black),
        "instructions": ParagraphStyle("instructions", parent=base["Normal"], fontName="Helvetica-Oblique", fontSize=9, textColor=colors.HexColor("#222222")),
        "question": ParagraphStyle("question", parent=base["Normal"], fontName="Helvetica", fontSize=10, leading=13.5, textColor=colors.black),
        "bubble": ParagraphStyle("bubble", parent=base["Normal"], fontName="Helvetica-Bold", fontSize=11, alignment=1, textColor=colors.black),
        "option": ParagraphStyle("option", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=12.5, textColor=colors.black),
        "small": ParagraphStyle("small", parent=base["Normal"], fontName="Helvetica", fontSize=8, leading=10.5, textColor=colors.HexColor("#222222")),
    }


def _append_student_sheet_story(
    story: list,
    assessment: Assessment,
    student: Student,
    issuance: WorksheetIssuance,
    questions: list[AssessmentQuestion],
    styles: dict[str, ParagraphStyle],
) -> None:
    qr_img = RLImage(_build_qr_buffer(issuance.qr_token), width=26 * mm, height=26 * mm)
    short_ref = issuance.qr_token[:10]

    header_left = [
        Paragraph("<b>LEARNLENS AI</b> &nbsp;|&nbsp; STUDENT WORKSHEET", styles["brand"]),
        Spacer(1, 2 * mm),
        Paragraph(_safe_text(assessment.title), styles["title"]),
        Paragraph(
            f"{_safe_text(assessment.classroom.display_name)} &bull; "
            f"{_safe_text(assessment.subject)} &bull; {len(questions)} Questions",
            styles["subtitle"],
        ),
    ]
    qr_cell = [qr_img, Paragraph(f"Sheet Ref: {_safe_text(short_ref)}", styles["qr_caption"])]

    usable_width = A4[0] - 32 * mm
    header_table = Table([[header_left, qr_cell]], colWidths=[usable_width - 32 * mm, 32 * mm])
    header_table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (1, 0), (1, 0), "CENTER"),
                ("LINEBELOW", (0, 0), (-1, -1), 1.4, colors.black),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 4 * mm))

    info_table = Table(
        [
            [
                Paragraph(f"<b>Student Name:</b> {_safe_text(student.name)}", styles["meta"]),
                Paragraph(f"<b>Roll Number:</b> {_safe_text(student.roll_number)}", styles["meta"]),
            ]
        ],
        colWidths=[usable_width * 0.65, usable_width * 0.35],
    )
    info_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, colors.black),
                ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 7),
                ("RIGHTPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(info_table)

    instructions_text = (
        assessment.instructions
        or "Fill in ONE circle completely for each question using a dark pencil or pen."
    )
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(f"<b>Instructions:</b> {_safe_text(instructions_text)}", styles["instructions"]))
    story.append(Spacer(1, 4 * mm))

    for q in questions:
        block = [
            Paragraph(f"<b>{q.question_order}.</b> {_safe_text(q.question_text)}", styles["question"]),
            Spacer(1, 1.5 * mm),
        ]
        if q.options:
            opt_keys = [k for k in ("A", "B", "C", "D") if k in q.options]
            opt_rows = [
                [
                    Paragraph("O", styles["bubble"]),
                    Paragraph(f"<b>{opt_key}.</b> {_safe_text(str(q.options.get(opt_key, '')))}", styles["option"]),
                ]
                for opt_key in opt_keys
            ]
            opt_table = Table(opt_rows, colWidths=[8 * mm, usable_width - 12 * mm])
            opt_table.setStyle(
                TableStyle(
                    [
                        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 2),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 2),
                        ("TOPPADDING", (0, 0), (-1, -1), 2),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ]
                )
            )
            block.append(opt_table)
        else:
            ans_line = "Answer: _______________________________________________"
            block.append(Paragraph(ans_line, styles["option"]))
        block.append(Spacer(1, 4 * mm))
        story.append(KeepTogether(block))


def render_worksheets_pdf(
    db: Session,
    assessment_id: str,
    *,
    student_id: str | None = None,
) -> tuple[bytes, str]:
    assessment = get_assessment_or_raise(db, assessment_id)
    if assessment.status not in {"approved", "ready_to_print", "scanning", "completed"}:
        raise ValidationAppError(
            "Please approve this assessment before downloading printable student worksheets."
        )
    questions = list_questions(db, assessment_id)
    if not questions:
        raise ValidationAppError("This assessment has no questions to print yet.")

    if student_id:
        student = db.scalar(
            select(Student).where(
                Student.id == student_id, Student.class_id == assessment.class_id
            )
        )
        if not student:
            raise NotFoundError("We could not find that student in this assessment's class.")
        students = [student]
        filename = f"worksheet-roll-{student.roll_number}.pdf"
    else:
        students = list(
            db.scalars(
                select(Student)
                .where(Student.class_id == assessment.class_id)
                .order_by(Student.roll_number.asc(), Student.name.asc())
            ).all()
        )
        if not students:
            raise ValidationAppError(
                "Add at least one student to this class before printing class worksheets."
            )
        filename = f"class-worksheets-{assessment.id[:12]}.pdf"

    styles = _build_pdf_styles()
    story: list = []
    for idx, student in enumerate(students):
        if idx > 0:
            story.append(PageBreak())
        issuance = _get_or_create_issuance(db, assessment, student)
        _append_student_sheet_story(story, assessment, student, issuance, questions, styles)

    if assessment.status == "approved":
        assessment.status = "ready_to_print"
    db.commit()

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{assessment.title} — Printable Worksheets",
    )
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue(), filename


def render_answer_key_pdf(db: Session, assessment_id: str) -> tuple[bytes, str]:
    assessment = get_assessment_or_raise(db, assessment_id)
    questions = list_questions(db, assessment_id)
    if not questions:
        raise ValidationAppError(
            "This assessment has no questions yet. Generate questions before printing an answer key."
        )

    styles = _build_pdf_styles()
    story: list = [
        Paragraph("<b>LEARNLENS AI</b> &nbsp;|&nbsp; TEACHER ANSWER KEY (CONFIDENTIAL)", styles["brand"]),
        Spacer(1, 2 * mm),
        Paragraph(_safe_text(assessment.title), styles["title"]),
        Paragraph(
            f"{_safe_text(assessment.classroom.display_name)} &bull; "
            f"{_safe_text(assessment.subject)} &bull; "
            f"Difficulty: {_safe_text(assessment.difficulty.capitalize())} &bull; "
            f"{len(questions)} Questions",
            styles["subtitle"],
        ),
        Spacer(1, 5 * mm),
    ]

    table_data = [
        [
            Paragraph("<b>#</b>", styles["small"]),
            Paragraph("<b>Ans</b>", styles["small"]),
            Paragraph("<b>Skill & Difficulty</b>", styles["small"]),
            Paragraph("<b>Explanation & Wrong-Option Notes</b>", styles["small"]),
        ]
    ]
    for q in questions:
        misc_lines = [
            f"<b>{k}:</b> {_safe_text(v)}"
            for k, v in (q.misconception_mappings or {}).items()
            if k != q.correct_option and str(v).strip()
        ]
        detail_html = f"<b>Answer:</b> {_safe_text(q.explanation)}"
        if misc_lines:
            detail_html += "<br/>" + "<br/>".join(misc_lines)

        table_data.append(
            [
                Paragraph(str(q.question_order), styles["small"]),
                Paragraph(f"<b>{q.correct_option}</b>", styles["small"]),
                Paragraph(
                    f"{_safe_text(q.skill)}<br/><i>{_safe_text(q.difficulty.capitalize())}</i>",
                    styles["small"],
                ),
                Paragraph(detail_html, styles["small"]),
            ]
        )

    usable_width = A4[0] - 32 * mm
    table = Table(
        table_data,
        colWidths=[10 * mm, 12 * mm, 46 * mm, usable_width - 68 * mm],
        repeatRows=1,
    )
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EAEAEA")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.black),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(table)

    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title=f"{assessment.title} — Teacher Answer Key",
    )
    doc.build(story, canvasmaker=_NumberedCanvas)
    return buffer.getvalue(), f"answer-key-{assessment.id[:12]}.pdf"