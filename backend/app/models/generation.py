"""Generation run tracking, provenance, and duplicate-history ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import JSON, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4()}"


class GenerationRun(Base):
    """Auditable record of each local question-generation run."""

    __tablename__ = "generation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("grn"))
    assessment_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("assessments.id", ondelete="CASCADE"), nullable=False, index=True
    )
    curriculum_version_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("curriculum_versions.id", ondelete="SET NULL"), nullable=True
    )
    generator_version: Mapped[str] = mapped_column(String(64), nullable=False)
    seed: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="completed")
    requested_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    generated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    stats: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class QuestionSource(Base):
    """Provenance record connecting a generated question to its engine, template, or content."""

    __tablename__ = "question_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("qsr"))
    question_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("assessment_questions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    template_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("question_templates.id", ondelete="SET NULL"), nullable=True
    )
    verified_content_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("verified_contents.id", ondelete="SET NULL"), nullable=True
    )
    engine_key: Mapped[str] = mapped_column(String(48), nullable=False)
    generation_method: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # algorithmic | template | verified_content
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)


class QuestionHistory(Base):
    """Normalized prompt history used to avoid repeating identical questions across runs."""

    __tablename__ = "question_history"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("qhs"))
    board_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    curriculum_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    grade_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subject_code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    chapter_name: Mapped[str | None] = mapped_column(String(220), nullable=True)
    topic_name: Mapped[str | None] = mapped_column(String(220), nullable=True)
    skill: Mapped[str | None] = mapped_column(String(160), nullable=True)
    question_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    normalized_prompt: Mapped[str] = mapped_column(Text, nullable=False)
    assessment_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("assessments.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    __table_args__ = (
        Index(
            "ix_question_history_scope",
            "board_code",
            "grade_number",
            "subject_code",
            "question_hash",
        ),
    )
