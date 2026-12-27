"""Assessment ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.assessment_question import AssessmentQuestion
    from app.models.classroom import Classroom
    from app.models.worksheet_issuance import WorksheetIssuance


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_assessment_id() -> str:
    return f"asm-{uuid4()}"


class Assessment(Base):
    """Stores skill-based assessment drafts and generated question workflows."""

    __tablename__ = "assessments"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=_new_assessment_id
    )
    class_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    subject: Mapped[str] = mapped_column(String(120), nullable=False)
    topic: Mapped[str | None] = mapped_column(String(200), nullable=True)
    selected_skills: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="balanced")
    question_count: Mapped[int] = mapped_column(Integer, nullable=False, default=10)
    format: Mapped[str] = mapped_column(
        String(32), nullable=False, default="multiple_choice"
    )
    instructions: Mapped[str | None] = mapped_column(Text, nullable=True)
    skill_allocations: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON, nullable=False, default=list
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="draft_blueprint"
    )

    # Curriculum & universal engine configuration (nullable for backward compatibility).
    board_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("boards.id", ondelete="SET NULL"), nullable=True
    )
    curriculum_version_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("curriculum_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    grade_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("grades.id", ondelete="SET NULL"), nullable=True
    )
    stream_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("streams.id", ondelete="SET NULL"), nullable=True
    )
    subject_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("subjects.id", ondelete="SET NULL"), nullable=True
    )
    chapter_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    question_types: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=lambda: ["mcq_single"]
    )
    bloom_distribution: Mapped[dict[str, int]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    generation_seed: Mapped[int | None] = mapped_column(Integer, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    classroom: Mapped[Classroom] = relationship(
        "Classroom", back_populates="assessments"
    )
    questions: Mapped[list[AssessmentQuestion]] = relationship(
        "AssessmentQuestion",
        back_populates="assessment",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="AssessmentQuestion.question_order",
    )
    worksheet_issuances: Mapped[list[WorksheetIssuance]] = relationship(
        "WorksheetIssuance",
        back_populates="assessment",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        Index("ix_assessments_status", "status"),
        Index("ix_assessments_subject", "subject"),
        Index("ix_assessments_created_at", "created_at"),
    )
