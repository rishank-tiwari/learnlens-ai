"""OmrScan ORM model storing QR verification, OMR detections, corrections, and evaluation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.student import Student
    from app.models.user import User
    from app.models.worksheet_issuance import WorksheetIssuance


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_scan_id() -> str:
    return f"scn-{uuid4()}"


class OmrScan(Base):
    """Stores one scanned OMR response sheet evaluation without retaining raw image bytes."""

    __tablename__ = "omr_scans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_scan_id)
    issuance_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("worksheet_issuances.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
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
    scanned_by_user_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    image_sha256: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="needs_review")
    alignment_status: Mapped[str] = mapped_column(String(32), nullable=False, default="aligned")
    quality_metrics: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    detections: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    evaluation: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    review_required_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    confirmed_by_user_id: Mapped[str | None] = mapped_column(
        String(64),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    issuance: Mapped[WorksheetIssuance] = relationship("WorksheetIssuance")
    assessment: Mapped[Assessment] = relationship("Assessment")
    student: Mapped[Student] = relationship("Student")
    scanned_by: Mapped[User | None] = relationship("User", foreign_keys=[scanned_by_user_id])
    confirmed_by: Mapped[User | None] = relationship("User", foreign_keys=[confirmed_by_user_id])

    __table_args__ = (
        UniqueConstraint("issuance_id", "image_sha256", name="uq_omr_scans_issuance_sha256"),
        Index("ix_omr_scans_assessment_status", "assessment_id", "status"),
    )
