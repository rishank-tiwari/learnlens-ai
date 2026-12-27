"""Pydantic schemas for Classroom endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


class ClassroomCreate(BaseModel):
    """Request payload for creating a new class."""

    grade: str = Field(min_length=1, max_length=64)
    subject: str = Field(min_length=1, max_length=120)
    section: str = Field(min_length=1, max_length=64)
    academic_year: str = Field(min_length=4, max_length=32)
    optional_label: str | None = Field(default=None, max_length=180)

    @field_validator("grade", "subject", "section", "academic_year")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty.")
        return cleaned

    @field_validator("optional_label")
    @classmethod
    def strip_label(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class ClassroomUpdate(BaseModel):
    """Partial update payload for an existing class."""

    grade: str | None = Field(default=None, min_length=1, max_length=64)
    subject: str | None = Field(default=None, min_length=1, max_length=120)
    section: str | None = Field(default=None, min_length=1, max_length=64)
    academic_year: str | None = Field(default=None, min_length=4, max_length=32)
    optional_label: str | None = Field(default=None, max_length=180)

    @field_validator("grade", "subject", "section", "academic_year")
    @classmethod
    def strip_non_empty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty.")
        return cleaned

    @field_validator("optional_label")
    @classmethod
    def strip_label(cls, value: str | None) -> str | None:
        return _strip_optional(value)


class ClassroomResponse(BaseModel):
    """API response model for a class."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    grade: str
    subject: str
    section: str
    academic_year: str
    optional_label: str | None = None
    student_count: int = 0
    created_at: datetime
    updated_at: datetime