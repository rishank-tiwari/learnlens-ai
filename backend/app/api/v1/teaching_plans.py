"""Ownership-scoped REST endpoints for recommendations, teaching plans, worksheet generation & PDFs."""

from __future__ import annotations

import re

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.teaching_plan import (
    GeneratePlanWorksheetRequest,
    GeneratePlanWorksheetResponse,
    RecommendationsResponse,
    RecommendationStateRequest,
    TeachingPlanCreate,
    TeachingPlanResponse,
    TeachingPlanUpdate,
)
from app.services import question_service, recommendation_service, teaching_plan_service
from app.services.teaching_plan_pdf import render_teaching_plan_pdf

router = APIRouter(prefix="/teaching-plans", tags=["Teaching Plans"])


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", value.strip()).strip("-")[:48] or "plan"


@router.get("/recommendations", response_model=RecommendationsResponse)
def get_recommendations(
    class_id: str | None = Query(default=None),
    subject: str | None = Query(default=None),
    low_score_threshold: float = Query(default=50.0, ge=10.0, le=95.0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RecommendationsResponse:
    return recommendation_service.generate_recommendations(
        db,
        current_user=current_user,
        class_id=None if not class_id or class_id == "all" else class_id,
        subject=None if not subject or subject == "all" else subject,
        low_score_threshold=low_score_threshold,
    )


@router.post("/recommendations/{recommendation_key:path}/state")
def update_recommendation_state(
    recommendation_key: str,
    payload: RecommendationStateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    rec = recommendation_service.update_recommendation_state(
        db, recommendation_key, payload, current_user=current_user
    )
    return {"recommendation_key": rec.recommendation_key, "status": rec.status, "linked_plan_id": rec.linked_plan_id}


@router.get("", response_model=list[TeachingPlanResponse])
def list_plans(
    class_id: str | None = Query(default=None),
    status_filter: str | None = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TeachingPlanResponse]:
    return teaching_plan_service.list_teaching_plans(
        db, current_user=current_user, class_id=class_id, status=status_filter
    )


@router.post("", response_model=TeachingPlanResponse, status_code=status.HTTP_201_CREATED)
def create_plan(
    payload: TeachingPlanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TeachingPlanResponse:
    return teaching_plan_service.create_teaching_plan(db, payload, current_user=current_user)


@router.get("/{plan_id}", response_model=TeachingPlanResponse)
def get_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TeachingPlanResponse:
    plan, cls = teaching_plan_service.get_owned_plan(db, plan_id, current_user=current_user)
    return teaching_plan_service._to_response(db, plan, cls)


@router.patch("/{plan_id}", response_model=TeachingPlanResponse)
def update_plan(
    plan_id: str,
    payload: TeachingPlanUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TeachingPlanResponse:
    return teaching_plan_service.update_teaching_plan(db, plan_id, payload, current_user=current_user)


@router.post("/{plan_id}/generate-worksheet", response_model=GeneratePlanWorksheetResponse)
def generate_worksheet(
    plan_id: str,
    payload: GeneratePlanWorksheetRequest | None = None,
    settings: Settings = Depends(get_settings),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GeneratePlanWorksheetResponse:
    return teaching_plan_service.generate_practice_worksheet_for_plan(
        db, plan_id, payload or GeneratePlanWorksheetRequest(), settings, current_user=current_user
    )


@router.get("/{plan_id}/pdf")
def export_plan_pdf(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    plan, cls = teaching_plan_service.get_owned_plan(db, plan_id, current_user=current_user)
    plan_resp = teaching_plan_service._to_response(db, plan, cls)
    linked_qs = (
        question_service.list_questions(db, plan.assessment_id, current_user=current_user)
        if plan.assessment_id
        else []
    )
    pdf_bytes = render_teaching_plan_pdf(plan_resp, linked_qs)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="teaching-plan-{_safe_name(plan.id[:12])}.pdf"'},
    )


@router.delete("/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    teaching_plan_service.delete_teaching_plan(db, plan_id, current_user=current_user)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
