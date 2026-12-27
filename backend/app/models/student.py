"""Student ORM model."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.classroom import Classroom


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_student_id() -> str:
    return f"stu-{uuid4()}"


class Student(Base):
    """Represents a student belonging to a single classroom roster."""

    __tablename__ = "students"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_student_id)
    class_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("classes.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    roll_number: Mapped[str] = mapped_column(String(40), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    classroom: Mapped[Classroom] = relationship("Classroom", back_populates="students")

    __table_args__ = (
        UniqueConstraint("class_id", "roll_number", name="uq_students_class_roll_number"),
        Index("ix_students_class_name", "class_id", "name"),
    )