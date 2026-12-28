"""Ownership-scoped REST endpoints for Learning Analytics, Student Progress & PDF exports."""

from __future__ import annotations

from datetime import date
import re

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AssessmentAnalyticsResponse,
    ClassAnalyticsResponse,
    IndicatorStateRequest,
    IndicatorStateResponse,
    StudentProgressResponse,
    TopicPerformanceItem,
)
from app.services import analytics_service
from app.services.analytics_pdf import (
    render_assessment_analytics_pdf,
    render_class_analytics_pdf,
    render_student_progress_pdf,
)

router = APIRouter(prefix="/analytics", tags=["Learning Analytics"])


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", value.strip()).strip("-")[:48] or "report"


@router.get("/overview", response_model=AnalyticsOverviewResponse)
def get_analytics_overview(
    class_id: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    assessment_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    low_score_threshold: float = Query(default=50.0, ge=10.0, le=95.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AnalyticsOverviewResponse:
    return analytics_service.get_overview_analytics(
        db,
        current_user=current_user,
        class_id=class_id or None,
        subject=subject or None,
        assessment_id=assessment_id or None,
        start_date=start_date,
        end_date=end_date,
        low_score_threshold=low_score_threshold,
    )


@router.get("/classes/{class_id}", response_model=ClassAnalyticsResponse)
def get_class_analytics(
    class_id: str,
    subject: str | None = Query(default=None),
    assessment_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    low_score_threshold: float = Query(default=50.0, ge=10.0, le=95.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ClassAnalyticsResponse:
    return analytics_service.get_class_analytics(
        db,
        class_id,
        current_user=current_user,
        subject=subject or None,
        assessment_id=assessment_id or None,
        start_date=start_date,
        end_date=end_date,
        low_score_threshold=low_score_threshold,
    )


@router.get("/students/{student_id}", response_model=StudentProgressResponse)
def get_student_progress(
    student_id: str,
    subject: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    low_score_threshold: float = Query(default=50.0, ge=10.0, le=95.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> StudentProgressResponse:
    return analytics_service.get_student_progress(
        db,
        student_id,
        current_user=current_user,
        subject=subject or None,
        start_date=start_date,
        end_date=end_date,
        low_score_threshold=low_score_threshold,
    )


@router.get("/assessments/{assessment_id}", response_model=AssessmentAnalyticsResponse)
def get_assessment_analytics(
    assessment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AssessmentAnalyticsResponse:
    return analytics_service.get_assessment_analytics(db, assessment_id, current_user=current_user)


@router.get("/topics/{class_id}", response_model=list[TopicPerformanceItem])
def get_class_topics(
    class_id: str,
    subject: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TopicPerformanceItem]:
    return analytics_service.get_topic_analytics(
        db,
        class_id,
        current_user=current_user,
        subject=subject or None,
        start_date=start_date,
        end_date=end_date,
    )


@router.post("/indicators/{indicator_key:path}/state", response_model=IndicatorStateResponse)
def update_indicator_state(
    indicator_key: str,
    payload: IndicatorStateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> IndicatorStateResponse:
    return analytics_service.set_indicator_state(db, indicator_key, payload, current_user=current_user)


@router.get("/classes/{class_id}/report/pdf")
def download_class_report_pdf(
    class_id: str,
    subject: str | None = Query(default=None),
    assessment_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    low_score_threshold: float = Query(default=50.0, ge=10.0, le=95.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    data = analytics_service.get_class_analytics(
        db, class_id, current_user=current_user, subject=subject or None,
        assessment_id=assessment_id or None, start_date=start_date, end_date=end_date,
        low_score_threshold=low_score_threshold,
    )
    pdf_bytes = render_class_analytics_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="class-report-{_safe_name(class_id[:12])}.pdf"'},
    )


@router.get("/students/{student_id}/report/pdf")
def download_student_report_pdf(
    student_id: str,
    subject: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    data = analytics_service.get_student_progress(
        db, student_id, current_user=current_user, subject=subject or None,
        start_date=start_date, end_date=end_date,
    )
    pdf_bytes = render_student_progress_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="student-progress-{_safe_name(data.roll_number)}.pdf"'},
    )


@router.get("/assessments/{assessment_id}/report/pdf")
def download_assessment_report_pdf(
    assessment_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    data = analytics_service.get_assessment_analytics(db, assessment_id, current_user=current_user)
    pdf_bytes = render_assessment_analytics_pdf(data)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="assessment-analysis-{_safe_name(assessment_id[:12])}.pdf"'},
    )
