"""Pydantic schemas for recommendations, teaching plans, plan steps, and worksheet generation."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

PlanLanguage = Literal["en", "hi", "gu"]
PlanMode = Literal["group", "individual"]
PlanDifficulty = Literal["very_easy", "easy", "balanced", "challenging"]
PlanStatus = Literal["draft", "acknowledged", "in_progress", "completed"]
RecStatus = Literal["active", "acknowledged", "dismissed", "planned"]


class RecommendationItem(BaseModel):
    recommendation_key: str
    category: str  # topic_revision | guided_practice | foundational_revision | difficulty_adjustment | small_group_activity | individual_support | further_assessment
    title: str
    reason: str
    evidence: str
    relevant_students: list[str] = Field(default_factory=list)
    class_id: str
    class_name: str
    subject: str
    chapter_name: str | None = None
    topic_name: str
    syllabus_verified: bool = False
    suggested_action: str
    priority: Literal["high", "medium", "low", "info"]
    confidence: Literal["high", "medium", "insufficient_data"]
    sample_count: int
    status: RecStatus = "active"
    linked_plan_id: str | None = None


class RecommendationsResponse(BaseModel):
    recommendations: list[RecommendationItem]
    confirmed_evaluations_used: int
    pending_scans_excluded: int
    insufficient_data_note: str | None = None


class RecommendationStateRequest(BaseModel):
    status: RecStatus


class TeachingPlanItemSchema(BaseModel):
    id: str | None = None
    step_order: int = Field(ge=1, le=30)
    phase: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=220)
    description: str = Field(min_length=1, max_length=2000)
    minutes: int = Field(ge=1, le=120, default=5)
    is_completed: bool = False


class TeachingPlanCreate(BaseModel):
    class_id: str = Field(min_length=1, max_length=64)
    title: str | None = Field(default=None, max_length=220)
    subject: str | None = Field(default=None, max_length=120)
    chapter_id: str | None = Field(default=None, max_length=64)
    topic_id: str | None = Field(default=None, max_length=64)
    chapter_name: str | None = Field(default=None, max_length=220)
    topic_name: str = Field(min_length=1, max_length=220)
    language: PlanLanguage = "en"
    mode: PlanMode = "group"
    difficulty: PlanDifficulty = "easy"
    duration_minutes: int = Field(ge=15, le=120, default=40)
    practice_question_count: int = Field(ge=1, le=25, default=5)
    recommendation_key: str | None = Field(default=None, max_length=220)
    learning_gap_override: str | None = Field(default=None, max_length=1000)
    teacher_notes: str | None = Field(default=None, max_length=2000)


class TeachingPlanUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=220)
    status: PlanStatus | None = None
    difficulty: PlanDifficulty | None = None
    duration_minutes: int | None = Field(default=None, ge=15, le=120)
    practice_question_count: int | None = Field(default=None, ge=1, le=25)
    sections: dict[str, Any] | None = None
    items: list[TeachingPlanItemSchema] | None = None
    teacher_notes: str | None = Field(default=None, max_length=2000)


class TeachingPlanResponse(BaseModel):
    id: str
    class_id: str
    class_name: str
    assessment_id: str | None = None
    chapter_id: str | None = None
    topic_id: str | None = None
    recommendation_key: str | None = None
    title: str
    subject: str
    grade: str
    chapter_name: str | None = None
    topic_name: str
    language: PlanLanguage
    mode: PlanMode
    difficulty: PlanDifficulty
    duration_minutes: int
    practice_question_count: int
    syllabus_verified: bool
    status: PlanStatus
    sections: dict[str, Any]
    items: list[TeachingPlanItemSchema]
    teacher_notes: str | None = None
    linked_question_count: int = 0
    acknowledged_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class GeneratePlanWorksheetRequest(BaseModel):
    difficulty: PlanDifficulty | None = None
    question_count: int | None = Field(default=None, ge=1, le=25)
    question_types: list[str] = Field(default_factory=lambda: ["mcq_single"])
    seed: int | None = None


class GeneratePlanWorksheetResponse(BaseModel):
    plan: TeachingPlanResponse
    assessment_id: str
    assessment_title: str
    generated_count: int
    is_valid: bool
    syllabus_verified: bool
