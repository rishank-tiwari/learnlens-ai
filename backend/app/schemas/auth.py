"""Pydantic schemas for authentication, user profiles, and admin ownership controls."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    full_name: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class AuthSessionResponse(BaseModel):
    user: UserResponse
    csrf_token: str
    expires_at: datetime


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class AdminUserStatusRequest(BaseModel):
    is_active: bool


class UnownedSummaryResponse(BaseModel):
    unowned_classes: int
    students_in_unowned_classes: int
    assessments_in_unowned_classes: int


class AssignUnownedRequest(BaseModel):
    target_user_id: str = Field(min_length=1, max_length=64)
    class_ids: list[str] | None = None


class AssignUnownedResponse(BaseModel):
    assigned_classes: int
    target_user_id: str
    target_user_email: str
