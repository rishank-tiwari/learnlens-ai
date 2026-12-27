"""Pydantic schemas for Assessment endpoints."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

DifficultyLiteral = Literal[
    "foundational",
    "balanced",
    "challenging",
    "very_easy",
    "easy",
    "medium",
    "hard",
    "very_hard",
]
FormatLiteral = Literal["multiple_choice", "mixed"]
StatusLiteral = Literal[
    "draft_blueprint",
    "generating_questions",
    "questions_ready",
    "needs_review",
    "approved",
    "ready_to_print",
    "scanning",
    "completed",
]


class SkillAllocationSchema(BaseModel):
    """Number of planned questions mapped to a single skill."""

    skill: str = Field(min_length=1, max_length=160)
    question_count: int = Field(ge=0, le=100)


class AssessmentCreate(BaseModel):
    """Request payload for creating a curriculum-aware assessment draft."""

    class_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=200)
    subject: str = Field(min_length=1, max_length=120)
    topic: str | None = Field(default=None, max_length=200)
    selected_skills: list[str] = Field(min_length=1, max_length=50)
    difficulty: DifficultyLiteral = "balanced"
    question_count: int = Field(ge=1, le=50, default=10)
    format: FormatLiteral = "multiple_choice"
    instructions: str | None = Field(default=None, max_length=1000)
    skill_allocations: list[SkillAllocationSchema] = Field(default_factory=list)
    status: StatusLiteral = "draft_blueprint"

    board_id: str | None = Field(default=None, max_length=64)
    curriculum_version_id: str | None = Field(default=None, max_length=64)
    grade_id: str | None = Field(default=None, max_length=64)
    stream_id: str | None = Field(default=None, max_length=64)
    subject_id: str | None = Field(default=None, max_length=64)
    chapter_id: str | None = Field(default=None, max_length=64)
    topic_id: str | None = Field(default=None, max_length=64)
    question_types: list[str] = Field(default_factory=lambda: ["mcq_single"])
    bloom_distribution: dict[str, int] = Field(default_factory=dict)
    generation_seed: int | None = None

    @field_validator("title", "subject", "class_id")
    @classmethod
    def strip_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty.")
        return cleaned

    @field_validator("topic", "instructions")
    @classmethod
    def strip_optional_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("selected_skills")
    @classmethod
    def clean_skills(cls, value: list[str]) -> list[str]:
        cleaned = [item.strip() for item in value if item.strip()]
        if not cleaned:
            raise ValueError("Select at least one skill.")
        return cleaned


class AssessmentUpdate(BaseModel):
    """Partial update payload for editing assessment metadata."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    subject: str | None = Field(default=None, min_length=1, max_length=120)
    topic: str | None = Field(default=None, max_length=200)
    selected_skills: list[str] | None = Field(default=None, min_length=1, max_length=50)
    difficulty: DifficultyLiteral | None = None
    question_count: int | None = Field(default=None, ge=1, le=50)
    format: FormatLiteral | None = None
    instructions: str | None = Field(default=None, max_length=1000)
    skill_allocations: list[SkillAllocationSchema] | None = None
    status: StatusLiteral | None = None
    board_id: str | None = Field(default=None, max_length=64)
    curriculum_version_id: str | None = Field(default=None, max_length=64)
    grade_id: str | None = Field(default=None, max_length=64)
    stream_id: str | None = Field(default=None, max_length=64)
    subject_id: str | None = Field(default=None, max_length=64)
    chapter_id: str | None = Field(default=None, max_length=64)
    topic_id: str | None = Field(default=None, max_length=64)
    question_types: list[str] | None = None
    bloom_distribution: dict[str, int] | None = None
    generation_seed: int | None = None


class AssessmentResponse(BaseModel):
    """API response model for an assessment."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    class_id: str
    class_name: str
    grade: str
    title: str
    subject: str
    topic: str | None = None
    selected_skills: list[str]
    difficulty: str
    question_count: int
    format: str
    instructions: str | None = None
    skill_allocations: list[SkillAllocationSchema]
    status: str
    board_id: str | None = None
    curriculum_version_id: str | None = None
    grade_id: str | None = None
    stream_id: str | None = None
    subject_id: str | None = None
    chapter_id: str | None = None
    topic_id: str | None = None
    question_types: list[str] = Field(default_factory=lambda: ["mcq_single"])
    bloom_distribution: dict[str, int] = Field(default_factory=dict)
    generation_seed: int | None = None
    generated_question_count: int = 0
    issued_worksheet_count: int = 0
    created_at: datetime
    updated_at: datetime
