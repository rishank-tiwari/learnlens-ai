"""Pydantic schemas for generated questions, validation, generator status, and worksheets."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

OptionKey = Literal["A", "B", "C", "D"]
DifficultyLevel = Literal[
    "foundational",
    "balanced",
    "challenging",
    "very_easy",
    "easy",
    "medium",
    "hard",
    "very_hard",
]


class QuestionResponse(BaseModel):
    """API response model for a persisted assessment question."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    assessment_id: str
    question_order: int
    question_type: str = "mcq_single"
    question_text: str
    options: dict[str, str]
    correct_option: str
    explanation: str
    skill: str
    difficulty: str
    cognitive_level: str = "understanding"
    misconception_mappings: dict[str, str]
    answer_data: dict[str, Any] | None = None
    provenance: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class QuestionUpdateRequest(BaseModel):
    """Teacher edit payload for an individual question."""

    question_text: str | None = Field(default=None, min_length=5, max_length=1200)
    options: dict[str, str] | None = None
    correct_option: str | None = Field(default=None, min_length=1, max_length=16)
    explanation: str | None = Field(default=None, min_length=5, max_length=1200)
    skill: str | None = Field(default=None, min_length=1, max_length=160)
    difficulty: DifficultyLevel | None = None
    misconception_mappings: dict[str, str] | None = None
    answer_data: dict[str, Any] | None = None


class ValidationIssue(BaseModel):
    """Single deterministic validation finding."""

    code: str
    severity: Literal["error", "warning"]
    message: str
    question_order: int | None = None
    question_id: str | None = None


class ValidationReport(BaseModel):
    """Result returned by the deterministic question validation engine."""

    is_valid: bool
    total_questions: int
    expected_count: int
    skill_counts: dict[str, int]
    issues: list[ValidationIssue]


class AIProviderStatusResponse(BaseModel):
    """Local question generator status (zero external API keys required)."""

    configured: bool = True
    provider: str | None = "learnlens_local"
    model: str | None = "universal-engine-v1.0.0"
    required_env_vars: list[str] = Field(default_factory=list)
    message: str = "Question Generator — Ready"


class GenerateQuestionsRequest(BaseModel):
    """Optional overrides when triggering local question generation."""

    topic: str | None = Field(default=None, max_length=200)
    replace_existing: bool = True
    seed: int | None = None
    allow_reuse: bool = False
    question_types: list[str] | None = None


class GenerationStatsSchema(BaseModel):
    """Statistics produced by the local generation orchestrator."""

    seed: int
    requested_count: int
    generated_count: int
    rejected_count: int
    duplicates_skipped: int
    methods_used: dict[str, int] = Field(default_factory=dict)
    question_types_used: dict[str, int] = Field(default_factory=dict)
    exhausted: bool = False
    exhaustion_note: str | None = None


class GenerationRunResponse(BaseModel):
    """Persisted record of a question-generation run."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    assessment_id: str
    generator_version: str
    seed: int
    status: str
    requested_count: int
    generated_count: int
    rejected_count: int
    stats: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    created_at: datetime
    completed_at: datetime | None = None


class GenerateQuestionsResponse(BaseModel):
    """Response summarizing generated questions, stats, and deterministic validation."""

    assessment_id: str
    status: str
    questions: list[QuestionResponse]
    validation: ValidationReport
    generation_stats: GenerationStatsSchema | None = None


class WorksheetIssuanceResponse(BaseModel):
    """Persisted issuance record mapping a student to an opaque QR token."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    assessment_id: str
    student_id: str
    student_name: str
    roll_number: str
    qr_token: str
    status: str
    issued_at: datetime


class IssueWorksheetsResponse(BaseModel):
    """Summary returned when issuing printable worksheets for a class."""

    assessment_id: str
    status: str
    issued_new_count: int
    total_worksheets: int
    worksheets: list[WorksheetIssuanceResponse]
