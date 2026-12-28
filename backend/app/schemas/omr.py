"""Pydantic schemas for OMR scanning, manual corrections, and evaluations."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

OptionChoice = Literal["A", "B", "C", "D"]


class OmrDetectionItem(BaseModel):
    question_id: str
    question_order: int
    skill: str
    detected_option: str | None = None
    final_option: str | None = None
    status: str  # marked | blank | multiple_marked | low_confidence
    confidence: float
    needs_review: bool
    bubble_scores: dict[str, float] = Field(default_factory=dict)
    marked_options: list[str] = Field(default_factory=list)
    teacher_corrected: bool = False
    corrected_at: str | None = None


class OmrQuestionResult(BaseModel):
    question_id: str
    question_order: int
    skill: str
    final_option: str | None = None
    correct_option: str
    outcome: str  # correct | incorrect | blank | needs_review
    marks_awarded: int


class OmrEvaluationSummary(BaseModel):
    eligible_mcq_count: int
    skipped_non_mcq_count: int
    correct_count: int
    incorrect_count: int
    blank_count: int
    review_pending_count: int
    total_marks: int
    max_marks: int
    percentage: float
    question_results: list[OmrQuestionResult] = Field(default_factory=list)


class OmrScanResponse(BaseModel):
    id: str
    issuance_id: str
    qr_token_preview: str
    assessment_id: str
    assessment_title: str
    class_id: str
    class_name: str
    student_id: str
    student_name: str
    roll_number: str
    image_sha256: str
    status: str
    alignment_status: str
    quality_metrics: dict[str, Any] = Field(default_factory=dict)
    detections: list[OmrDetectionItem] = Field(default_factory=list)
    evaluation: OmrEvaluationSummary
    review_required_count: int
    confirmed_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class CorrectionItem(BaseModel):
    question_id: str = Field(min_length=1, max_length=64)
    selected_option: OptionChoice | None = None  # None means explicitly marked Blank


class OmrCorrectionsRequest(BaseModel):
    corrections: list[CorrectionItem] = Field(min_length=1, max_length=50)
    notes: str | None = Field(default=None, max_length=1000)


class OmrConfirmRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=1000)
