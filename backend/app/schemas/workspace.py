"""Pydantic schemas for safe, idempotent localStorage workspace migration."""

from pydantic import BaseModel, ConfigDict, Field


class LegacySkillAllocation(BaseModel):
    model_config = ConfigDict(extra="ignore")

    skill: str
    questionCount: int | None = None
    question_count: int | None = None


class LegacyClassroom(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    name: str | None = None
    optional_label: str | None = None
    grade: str
    subject: str
    section: str
    academicYear: str | None = None
    academic_year: str | None = None
    createdAt: str | None = None
    created_at: str | None = None


class LegacyStudent(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    classId: str | None = None
    class_id: str | None = None
    rollNumber: str | None = None
    roll_number: str | None = None
    fullName: str | None = None
    name: str | None = None
    notes: str | None = None
    createdAt: str | None = None
    created_at: str | None = None


class LegacyAssessment(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    title: str
    classId: str | None = None
    class_id: str | None = None
    subject: str
    skills: list[str] | None = None
    selected_skills: list[str] | None = None
    difficulty: str = "balanced"
    questionCount: int | None = None
    question_count: int | None = None
    format: str = "multiple_choice"
    instructions: str | None = None
    skillAllocations: list[LegacySkillAllocation] | None = None
    skill_allocations: list[LegacySkillAllocation] | None = None
    status: str = "draft_blueprint"
    createdAt: str | None = None
    created_at: str | None = None
    updatedAt: str | None = None
    updated_at: str | None = None


class WorkspaceImportRequest(BaseModel):
    """Payload mirroring learnlens_ai_workspace_v1 localStorage structure."""

    classes: list[LegacyClassroom] = Field(default_factory=list)
    students: list[LegacyStudent] = Field(default_factory=list)
    assessments: list[LegacyAssessment] = Field(default_factory=list)


class WorkspaceImportResponse(BaseModel):
    """Idempotent migration summary."""

    classes_imported: int = 0
    classes_skipped: int = 0
    students_imported: int = 0
    students_skipped: int = 0
    assessments_imported: int = 0
    assessments_skipped: int = 0
    warnings: list[str] = Field(default_factory=list)