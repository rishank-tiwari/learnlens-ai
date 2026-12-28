"""Pydantic schemas for Learning Analytics, Student Progress Tracking & Attention Indicators."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

IndicatorStatus = Literal["active", "acknowledged", "dismissed"]


class ScoreBucket(BaseModel):
    label: str
    min_pct: int
    max_pct: int
    count: int


class ResponseDistribution(BaseModel):
    correct_count: int
    incorrect_count: int
    blank_count: int
    skipped_non_mcq_count: int
    total_evaluated_mcqs: int


class TopicPerformanceItem(BaseModel):
    topic_name: str
    source_type: str  # verified_topic | imported_topic | skill_label
    syllabus_verified: bool
    evaluated_responses: int
    correct_count: int
    incorrect_count: int
    blank_count: int
    accuracy_pct: float | None = None
    sufficient_sample: bool
    needs_practice: bool
    sample_note: str


class QuestionPerformanceItem(BaseModel):
    question_id: str
    question_order: int
    skill: str
    question_text_preview: str
    correct_option: str
    evaluated_responses: int
    correct_count: int
    incorrect_count: int
    blank_count: int
    correct_pct: float
    incorrect_pct: float
    blank_pct: float
    frequently_missed: bool


class StudentSummaryRow(BaseModel):
    student_id: str
    student_name: str
    roll_number: str
    class_id: str
    class_name: str
    confirmed_assessments: int
    pending_scans: int
    average_pct: float | None = None
    previous_pct: float | None = None
    latest_pct: float | None = None
    delta_pct: float | None = None
    comparable_delta: bool = False
    correct_count: int = 0
    incorrect_count: int = 0
    blank_count: int = 0
    skipped_non_mcq_count: int = 0
    trend_status: str = "no_data"  # improving | steady | declining | needs_support | no_data


class AttentionIndicator(BaseModel):
    indicator_key: str
    rule_code: str  # repeated_low_score | significant_decline | missed_assessments | low_topic_accuracy
    severity: Literal["high", "medium", "info"]
    entity_type: Literal["student", "topic"]
    entity_id: str
    entity_label: str
    class_id: str
    class_name: str
    observation: str
    evidence: str
    status: IndicatorStatus = "active"


class RecentEvaluationActivity(BaseModel):
    scan_id: str
    student_id: str
    student_name: str
    roll_number: str
    assessment_id: str
    assessment_title: str
    subject: str
    class_name: str
    total_marks: int
    max_marks: int
    percentage: float
    confirmed_at: datetime


class ClassPerformanceSummary(BaseModel):
    class_id: str
    class_name: str
    grade: str
    subject: str
    total_students: int
    participating_students: int
    confirmed_evaluations: int
    pending_scans: int
    total_assessments: int
    average_pct: float | None = None
    highest_pct: float | None = None
    lowest_pct: float | None = None
    completion_pct: float = 0.0
    response_distribution: ResponseDistribution
    score_distribution: list[ScoreBucket]


class AssessmentSummaryCard(BaseModel):
    assessment_id: str
    title: str
    subject: str
    class_id: str
    class_name: str
    status: str
    confirmed_count: int
    pending_scans: int
    average_pct: float | None = None
    latest_evaluated_at: datetime | None = None


class AnalyticsOverviewResponse(BaseModel):
    total_classes: int
    total_students: int
    participating_students: int
    confirmed_evaluations: int
    pending_scans: int
    average_pct: float | None = None
    highest_pct: float | None = None
    lowest_pct: float | None = None
    completion_pct: float = 0.0
    low_score_threshold: float
    subjects_available: list[str]
    response_distribution: ResponseDistribution
    score_distribution: list[ScoreBucket]
    topic_performance: list[TopicPerformanceItem]
    student_summaries: list[StudentSummaryRow]
    assessments: list[AssessmentSummaryCard]
    indicators: list[AttentionIndicator]
    recent_activity: list[RecentEvaluationActivity]


class ClassAnalyticsResponse(BaseModel):
    summary: ClassPerformanceSummary
    low_score_threshold: float
    assessments: list[AssessmentSummaryCard]
    student_summaries: list[StudentSummaryRow]
    topic_performance: list[TopicPerformanceItem]
    indicators: list[AttentionIndicator]
    recent_activity: list[RecentEvaluationActivity]


class AssessmentAnalyticsResponse(BaseModel):
    assessment_id: str
    title: str
    subject: str
    class_id: str
    class_name: str
    total_students: int
    participating_students: int
    confirmed_evaluations: int
    pending_scans: int
    eligible_mcq_count: int
    skipped_non_mcq_count: int
    average_pct: float | None = None
    highest_pct: float | None = None
    lowest_pct: float | None = None
    completion_pct: float = 0.0
    response_distribution: ResponseDistribution
    score_distribution: list[ScoreBucket]
    question_performance: list[QuestionPerformanceItem]
    topic_performance: list[TopicPerformanceItem]


class StudentAssessmentHistoryItem(BaseModel):
    scan_id: str
    assessment_id: str
    assessment_title: str
    subject: str
    topic_label: str | None = None
    total_marks: int
    max_marks: int
    percentage: float
    correct_count: int
    incorrect_count: int
    blank_count: int
    skipped_non_mcq_count: int
    confirmed_at: datetime
    comparable_group: str


class StudentProgressResponse(BaseModel):
    student_id: str
    student_name: str
    roll_number: str
    class_id: str
    class_name: str
    grade: str
    confirmed_assessments: int
    pending_scans: int
    average_pct: float | None = None
    highest_pct: float | None = None
    lowest_pct: float | None = None
    response_distribution: ResponseDistribution
    history: list[StudentAssessmentHistoryItem]
    topic_performance: list[TopicPerformanceItem]
    strengths: list[TopicPerformanceItem]
    needs_practice: list[TopicPerformanceItem]
    indicators: list[AttentionIndicator]
    sample_note: str


class IndicatorStateRequest(BaseModel):
    status: IndicatorStatus
    notes: str | None = Field(default=None, max_length=500)


class IndicatorStateResponse(BaseModel):
    indicator_key: str
    status: IndicatorStatus
    notes: str | None = None
    updated_at: datetime
