"""Service layer for OMR answer-sheet PDFs, QR+OMR scanning, manual corrections, and evaluation."""

from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.classroom import Classroom
from app.models.omr_scan import OmrScan
from app.models.student import Student
from app.models.user import User
from app.models.worksheet_issuance import WorksheetIssuance
from app.schemas.omr import OmrCorrectionsRequest, OmrEvaluationSummary, OmrScanResponse
from app.services.assessment_service import get_assessment_or_raise
from app.services.classroom_service import assert_classroom_access
from app.services.omr.layout import MAX_OMR_QUESTIONS, OPTION_KEYS
from app.services.omr.pdf import (
    is_eligible_omr_mcq,
    render_evaluation_report_pdf,
    render_omr_answer_sheet_pdf,
)
from app.services.omr.scanner import ScanError, scan_omr_sheet
from app.services.question_service import list_questions
from app.services.worksheet_service import _curriculum_badge_text, _get_or_create_issuance


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _safe_filename(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", value.strip()).strip("-")[:48] or "omr"


def _compute_evaluation(
    detections: list[dict[str, Any]],
    questions_by_id: dict[str, AssessmentQuestion],
    skipped_non_mcq_count: int,
) -> dict[str, Any]:
    correct = 0
    incorrect = 0
    blank = 0
    pending = 0
    results: list[dict[str, Any]] = []

    for det in detections:
        qid = str(det["question_id"])
        q = questions_by_id.get(qid)
        if not q:
            continue
        final_opt = det.get("final_option")
        needs_review = bool(det.get("needs_review"))
        correct_opt = str(q.correct_option)

        if needs_review:
            outcome = "needs_review"
            marks = 0
            pending += 1
        elif not final_opt:
            outcome = "blank"
            marks = 0
            blank += 1
        elif final_opt == correct_opt:
            outcome = "correct"
            marks = 1
            correct += 1
        else:
            outcome = "incorrect"
            marks = 0
            incorrect += 1

        results.append({
            "question_id": qid,
            "question_order": int(det["question_order"]),
            "skill": str(det.get("skill", q.skill)),
            "final_option": final_opt,
            "correct_option": correct_opt,
            "outcome": outcome,
            "marks_awarded": marks,
        })

    max_marks = len(results)
    percentage = round((correct / max_marks) * 100.0, 1) if max_marks > 0 else 0.0
    return {
        "eligible_mcq_count": max_marks,
        "skipped_non_mcq_count": skipped_non_mcq_count,
        "correct_count": correct,
        "incorrect_count": incorrect,
        "blank_count": blank,
        "review_pending_count": pending,
        "total_marks": correct,
        "max_marks": max_marks,
        "percentage": percentage,
        "question_results": results,
    }


def _to_response(
    scan: OmrScan,
    issuance: WorksheetIssuance,
    assessment: Assessment,
    student: Student,
    classroom: Classroom,
) -> OmrScanResponse:
    return OmrScanResponse(
        id=scan.id,
        issuance_id=scan.issuance_id,
        qr_token_preview=issuance.qr_token[:12],
        assessment_id=assessment.id,
        assessment_title=assessment.title,
        class_id=classroom.id,
        class_name=classroom.display_name,
        student_id=student.id,
        student_name=student.name,
        roll_number=student.roll_number,
        image_sha256=scan.image_sha256,
        status=scan.status,
        alignment_status=scan.alignment_status,
        quality_metrics=scan.quality_metrics or {},
        detections=scan.detections or [],
        evaluation=OmrEvaluationSummary.model_validate(scan.evaluation or {}),
        review_required_count=scan.review_required_count,
        confirmed_at=scan.confirmed_at,
        notes=scan.notes,
        created_at=scan.created_at,
        updated_at=scan.updated_at,
    )


def _get_owned_scan_bundle(
    db: Session,
    scan_id: str,
    *,
    current_user: User | None = None,
) -> tuple[OmrScan, WorksheetIssuance, Assessment, Student, Classroom]:
    row = db.execute(
        select(OmrScan, WorksheetIssuance, Assessment, Student, Classroom)
        .join(WorksheetIssuance, OmrScan.issuance_id == WorksheetIssuance.id)
        .join(Assessment, OmrScan.assessment_id == Assessment.id)
        .join(Student, OmrScan.student_id == Student.id)
        .join(Classroom, Assessment.class_id == Classroom.id)
        .where(OmrScan.id == scan_id)
    ).first()
    if not row:
        raise NotFoundError("We could not find that scanned worksheet evaluation.")
    scan, iss, asm, stu, cls = row
    assert_classroom_access(cls, current_user)
    return scan, iss, asm, stu, cls


def render_omr_sheets_pdf(
    db: Session,
    assessment_id: str,
    *,
    student_id: str | None = None,
    current_user: User | None = None,
) -> tuple[bytes, str]:
    assessment = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    if assessment.status not in {"approved", "ready_to_print", "scanning", "completed"}:
        raise ValidationAppError(
            "Please approve this assessment before downloading printable OMR answer sheets."
        )
    questions = list_questions(db, assessment_id)
    eligible = [q for q in questions if is_eligible_omr_mcq(q)]
    if not eligible:
        raise ValidationAppError(
            "This assessment has no single-answer MCQ questions eligible for OMR bubble grading."
        )

    if student_id:
        student = db.scalar(
            select(Student).where(
                Student.id == student_id, Student.class_id == assessment.class_id
            )
        )
        if not student:
            raise NotFoundError("We could not find that student in this assessment's class.")
        students = [student]
        filename = f"omr-sheet-roll-{_safe_filename(student.roll_number)}.pdf"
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
                "Add at least one student to this class before printing OMR answer sheets."
            )
        filename = f"omr-sheets-{_safe_filename(assessment.id[:12])}.pdf"

    issuances_by_student: dict[str, WorksheetIssuance] = {}
    for student in students:
        issuances_by_student[student.id] = _get_or_create_issuance(db, assessment, student)
    if assessment.status == "approved":
        assessment.status = "ready_to_print"
    db.commit()

    curriculum_label = _curriculum_badge_text(db, assessment)
    pdf_bytes = render_omr_answer_sheet_pdf(
        assessment=assessment,
        students=students,
        issuances_by_student_id=issuances_by_student,
        questions=questions,
        curriculum_label=curriculum_label,
    )
    return pdf_bytes, filename


def process_omr_upload(
    db: Session,
    raw_bytes: bytes,
    *,
    current_user: User,
) -> OmrScanResponse:
    """Decode QR from uploaded photo, enforce ownership, run OMR, and save scan record."""
    # First validate image & decode QR ONLY (no student/assessment ID trusted from client!)
    from app.services.omr.scanner import QR_TOKEN_RE, decode_qr_from_image, load_and_validate_image

    try:
        gray_img, image_sha256, _ = load_and_validate_image(raw_bytes)
        qr = decode_qr_from_image(gray_img)
    except ScanError as exc:
        raise ValidationAppError(exc.message) from exc

    if not QR_TOKEN_RE.match(qr.token):
        raise ValidationAppError("This QR code does not belong to a LearnLens AI worksheet.")

    row = db.execute(
        select(WorksheetIssuance, Student, Assessment, Classroom)
        .join(Student, WorksheetIssuance.student_id == Student.id)
        .join(Assessment, WorksheetIssuance.assessment_id == Assessment.id)
        .join(Classroom, Assessment.class_id == Classroom.id)
        .where(WorksheetIssuance.qr_token == qr.token)
    ).first()
    if not row:
        raise NotFoundError("This QR sheet reference was not found in LearnLens AI.")

    issuance, student, assessment, classroom = row
    assert_classroom_access(classroom, current_user)

    if assessment.status not in {"approved", "ready_to_print", "scanning", "completed"}:
        raise ValidationAppError("This assessment is not approved for scanning yet.")

    # Duplicate scan & duplicate confirmed evaluation checks
    dup_img = db.scalar(
        select(OmrScan).where(
            OmrScan.issuance_id == issuance.id,
            OmrScan.image_sha256 == image_sha256,
        )
    )
    if dup_img:
        raise ConflictError(
            f"This exact worksheet photo was already scanned for {student.name} (Roll {student.roll_number}). "
            "Open it from Scan History or delete the previous scan first."
        )

    existing_confirmed = db.scalar(
        select(OmrScan).where(
            OmrScan.issuance_id == issuance.id,
            OmrScan.status == "confirmed",
        )
    )
    if existing_confirmed:
        raise ConflictError(
            f"An evaluation for {student.name} (Roll {student.roll_number}) is already confirmed. "
            "Delete the existing confirmed scan before submitting a replacement."
        )

    all_questions = list_questions(db, assessment.id)
    eligible_questions = [q for q in all_questions if is_eligible_omr_mcq(q)][:MAX_OMR_QUESTIONS]
    skipped_non_mcq_count = len(all_questions) - len(eligible_questions)
    if not eligible_questions:
        raise ValidationAppError(
            "This assessment has no single-answer MCQ questions eligible for OMR grading."
        )

    try:
        scan_out = scan_omr_sheet(
            raw_bytes,
            [
                {
                    "id": q.id,
                    "question_order": q.question_order,
                    "skill": q.skill,
                }
                for q in eligible_questions
            ],
        )
    except ScanError as exc:
        raise ValidationAppError(exc.message) from exc

    q_by_id = {q.id: q for q in eligible_questions}
    detections_json: list[dict[str, Any]] = [
        {
            "question_id": d.question_id,
            "question_order": d.question_order,
            "skill": d.skill,
            "detected_option": d.detected_option,
            "final_option": d.detected_option if not d.needs_review else None,
            "status": d.status,
            "confidence": d.confidence,
            "needs_review": d.needs_review,
            "bubble_scores": d.bubble_scores,
            "marked_options": d.marked_options,
            "teacher_corrected": False,
            "corrected_at": None,
        }
        for d in scan_out.detections
    ]

    evaluation = _compute_evaluation(detections_json, q_by_id, skipped_non_mcq_count)
    review_count = int(evaluation["review_pending_count"])
    scan_status = "needs_review" if review_count > 0 else "ready_to_confirm"

    scan = OmrScan(
        issuance_id=issuance.id,
        assessment_id=assessment.id,
        student_id=student.id,
        scanned_by_user_id=current_user.id,
        image_sha256=scan_out.image_sha256,
        status=scan_status,
        alignment_status=scan_out.alignment_status,
        quality_metrics=scan_out.quality_metrics,
        detections=detections_json,
        evaluation=evaluation,
        review_required_count=review_count,
    )
    if assessment.status == "ready_to_print":
        assessment.status = "scanning"
    if issuance.status == "issued":
        issuance.status = "scanned"

    db.add(scan)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError(
            "This worksheet image was already submitted for this student."
        ) from exc
    db.refresh(scan)
    return _to_response(scan, issuance, assessment, student, classroom)


def list_scans(
    db: Session,
    *,
    current_user: User,
    assessment_id: str | None = None,
) -> list[OmrScanResponse]:
    stmt = (
        select(OmrScan, WorksheetIssuance, Assessment, Student, Classroom)
        .join(WorksheetIssuance, OmrScan.issuance_id == WorksheetIssuance.id)
        .join(Assessment, OmrScan.assessment_id == Assessment.id)
        .join(Student, OmrScan.student_id == Student.id)
        .join(Classroom, Assessment.class_id == Classroom.id)
    )
    if current_user.role != "ADMIN":
        stmt = stmt.where(Classroom.owner_user_id == current_user.id)
    if assessment_id:
        stmt = stmt.where(OmrScan.assessment_id == assessment_id)
    stmt = stmt.order_by(OmrScan.created_at.desc()).limit(100)
    rows = db.execute(stmt).all()
    return [_to_response(s, i, a, st, c) for s, i, a, st, c in rows]


def get_scan(db: Session, scan_id: str, *, current_user: User) -> OmrScanResponse:
    s, i, a, st, c = _get_owned_scan_bundle(db, scan_id, current_user=current_user)
    return _to_response(s, i, a, st, c)


def apply_manual_corrections(
    db: Session,
    scan_id: str,
    payload: OmrCorrectionsRequest,
    *,
    current_user: User,
) -> OmrScanResponse:
    scan, iss, asm, stu, cls = _get_owned_scan_bundle(db, scan_id, current_user=current_user)
    if scan.status == "confirmed":
        raise ConflictError("This evaluation is already confirmed and locked. Delete and re-scan if you need to replace it.")

    all_questions = list_questions(db, asm.id)
    eligible = [q for q in all_questions if is_eligible_omr_mcq(q)][:MAX_OMR_QUESTIONS]
    skipped_count = len(all_questions) - len(eligible)
    q_by_id = {q.id: q for q in eligible}

    corr_map = {c.question_id: c.selected_option for c in payload.corrections}
    now_iso = _utc_now().isoformat()
    updated_detections: list[dict[str, Any]] = []
    matched_any = False

    for d in (scan.detections or []):
        item = dict(d)
        qid = str(item["question_id"])
        if qid in corr_map:
            chosen = corr_map[qid]
            if chosen is not None and chosen not in OPTION_KEYS:
                raise ValidationAppError(f"Invalid option '{chosen}'. Choose A, B, C, D, or blank.")
            item["final_option"] = chosen
            item["needs_review"] = False
            item["teacher_corrected"] = True
            item["corrected_at"] = now_iso
            matched_any = True
        updated_detections.append(item)

    if not matched_any:
        raise ValidationAppError("No matching questions were found in this scan for the submitted corrections.")

    evaluation = _compute_evaluation(updated_detections, q_by_id, skipped_count)
    review_count = int(evaluation["review_pending_count"])

    scan.detections = updated_detections
    scan.evaluation = evaluation
    scan.review_required_count = review_count
    scan.status = "needs_review" if review_count > 0 else "ready_to_confirm"
    if payload.notes is not None:
        scan.notes = payload.notes.strip() or None

    db.commit()
    db.refresh(scan)
    return _to_response(scan, iss, asm, stu, cls)


def confirm_scan_evaluation(
    db: Session,
    scan_id: str,
    *,
    notes: str | None = None,
    current_user: User,
) -> OmrScanResponse:
    scan, iss, asm, stu, cls = _get_owned_scan_bundle(db, scan_id, current_user=current_user)
    if scan.status == "confirmed":
        raise ConflictError("This evaluation has already been confirmed.")
    if scan.review_required_count > 0:
        raise ValidationAppError(
            f"{scan.review_required_count} question(s) still need manual review before this evaluation can be confirmed."
        )

    other_confirmed = db.scalar(
        select(OmrScan).where(
            OmrScan.issuance_id == iss.id,
            OmrScan.status == "confirmed",
            OmrScan.id != scan.id,
        )
    )
    if other_confirmed:
        raise ConflictError(
            "Another scan is already confirmed for this student worksheet. Delete it first before confirming a new one."
        )

    scan.status = "confirmed"
    scan.confirmed_at = _utc_now()
    scan.confirmed_by_user_id = current_user.id
    if notes is not None:
        scan.notes = notes.strip() or None
    iss.status = "evaluated"

    db.commit()
    db.refresh(scan)
    return _to_response(scan, iss, asm, stu, cls)


def export_scan_report_pdf(
    db: Session,
    scan_id: str,
    *,
    current_user: User,
) -> tuple[bytes, str]:
    scan, iss, asm, stu, _ = _get_owned_scan_bundle(db, scan_id, current_user=current_user)
    pdf_bytes = render_evaluation_report_pdf(scan, asm, stu, iss)
    filename = f"evaluation-report-roll-{_safe_filename(stu.roll_number)}.pdf"
    return pdf_bytes, filename


def delete_scan(db: Session, scan_id: str, *, current_user: User) -> None:
    scan, iss, _, _, _ = _get_owned_scan_bundle(db, scan_id, current_user=current_user)
    was_confirmed = scan.status == "confirmed"
    db.delete(scan)
    if was_confirmed:
        iss.status = "issued"
    db.commit()
