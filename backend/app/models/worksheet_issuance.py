"""WorksheetIssuance ORM model linking assessments, students, and opaque QR tokens."""

from __future__ import annotations

from datetime import datetime, timezone
import secrets
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.student import Student


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_issuance_id() -> str:
    return f"wrk-{uuid4()}"


def generate_opaque_qr_token() -> str:
    """Return a cryptographically strong, non-guessable QR token containing zero PII."""
    return f"ll_{secrets.token_urlsafe(24)}"


class WorksheetIssuance(Base):
    """Tracks each printed student worksheet and its opaque QR identification token."""

    __tablename__ = "worksheet_issuances"

    id: Mapped[str] = mapped_column(
        String(64), primary_key=True, default=_new_issuance_id
    )
    assessment_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("assessments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    student_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("students.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    qr_token: Mapped[str] = mapped_column(
        String(96),
        nullable=False,
        unique=True,
        default=generate_opaque_qr_token,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="issued")
    issued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )

    assessment: Mapped[Assessment] = relationship(
        "Assessment", back_populates="worksheet_issuances"
    )
    student: Mapped[Student] = relationship("Student")

    __table_args__ = (
        UniqueConstraint(
            "assessment_id", "student_id", name="uq_worksheet_assessment_student"
        ),
        Index("ix_worksheet_issuances_qr_token", "qr_token", unique=True),
    )