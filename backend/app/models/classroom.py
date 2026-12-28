"""Classroom ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.student import Student


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_class_id() -> str:
    return f"cls-{uuid4()}"


class Classroom(Base):
    """Represents a teacher's class/section."""

    __tablename__ = "classes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_class_id)
    # Nullable for backward-compatible migration of pre-auth records; unassigned rows
    # remain invisible to regular TEACHER accounts until an ADMIN assigns ownership.
    owner_user_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    grade: Mapped[str] = mapped_column(String(64), nullable=False)
    subject: Mapped[str] = mapped_column(String(120), nullable=False)
    section: Mapped[str] = mapped_column(String(64), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False)
    optional_label: Mapped[str | None] = mapped_column(String(180), nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    students: Mapped[list[Student]] = relationship(
        "Student",
        back_populates="classroom",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    assessments: Mapped[list[Assessment]] = relationship(
        "Assessment",
        back_populates="classroom",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    __table_args__ = (
        Index("ix_classes_grade_subject", "grade", "subject"),
        Index("ix_classes_academic_year", "academic_year"),
    )

    @property
    def display_name(self) -> str:
        """Return the teacher-facing label or a sensible default name."""
        if self.optional_label and self.optional_label.strip():
            return self.optional_label.strip()
        suffix = f" — Section {self.section}" if self.section.strip() else ""
        return f"{self.grade} {self.subject}{suffix}"