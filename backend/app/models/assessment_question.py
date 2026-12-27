"""AssessmentQuestion ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.assessment import Assessment


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_question_id() -> str:
    return f"qst-{uuid4()}"


class AssessmentQuestion(Base):
    """Individual validated question belonging to an assessment."""

    __tablename__ = "assessment_questions"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=_new_question_id
    )
    assessment_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    question_order: Mapped[int] = mapped_column(Integer, nullable=False)
    question_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default="mcq_single"
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[dict[str, str]] = mapped_column(JSON, nullable=False)
    correct_option: Mapped[str] = mapped_column(String(16), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    skill: Mapped[str] = mapped_column(String(160), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    cognitive_level: Mapped[str] = mapped_column(
        String(32), nullable=False, default="understanding"
    )
    misconception_mappings: Mapped[dict[str, str]] = mapped_column(
        JSON, nullable=False, default=dict
    )
    answer_data: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    provenance: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    assessment: Mapped[Assessment] = relationship(
        "Assessment", back_populates="questions"
    )

    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "question_order", name="uq_assessment_question_order"
        ),
        Index("ix_assessment_questions_skill", "assessment_id", "skill"),
    )
