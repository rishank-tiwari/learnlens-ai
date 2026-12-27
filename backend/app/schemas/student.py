"""Pydantic schemas for Student and bulk import endpoints."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StudentCreate(BaseModel):
    """Request payload for adding a student to a class."""

    name: str = Field(min_length=2, max_length=160)
    roll_number: str = Field(min_length=1, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "roll_number")
    @classmethod
    def strip_required(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class StudentUpdate(BaseModel):
    """Partial update payload for an existing student."""

    name: str | None = Field(default=None, min_length=2, max_length=160)
    roll_number: str | None = Field(default=None, min_length=1, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)

    @field_validator("name", "roll_number")
    @classmethod
    def strip_optional_required(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be empty.")
        return cleaned

    @field_validator("notes")
    @classmethod
    def strip_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class StudentResponse(BaseModel):
    """API response model for a student."""

    model_config = ConfigDict(from_attributes=True)

    id: str
    class_id: str
    name: str
    roll_number: str
    notes: str | None = None
    created_at: datetime
    updated_at: datetime


class BulkStudentItem(BaseModel):
    """Single row in a bulk student import request."""

    name: str = Field(min_length=1, max_length=160)
    roll_number: str = Field(min_length=1, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)


class BulkStudentImportRequest(BaseModel):
    """Request payload for POST /classes/{class_id}/students/bulk."""

    students: list[BulkStudentItem] = Field(min_length=1, max_length=500)


class BulkStudentImportResponse(BaseModel):
    """Response payload summarizing imported students."""

    imported_count: int
    items: list[StudentResponse]