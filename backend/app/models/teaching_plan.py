"""ORM models for structured teaching plans, ordered steps, and recommendation states."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

if TYPE_CHECKING:
    from app.models.assessment import Assessment
    from app.models.classroom import Classroom


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_plan_id() -> str:
    return f"tpl-{uuid4()}"


def _new_item_id() -> str:
    return f"tpi-{uuid4()}"


def _new_rec_state_id() -> str:
    return f"rcs-{uuid4()}"


class TeachingPlan(Base):
    """Teacher-owned structured teaching plan built from confirmed analytics and curriculum."""

    __tablename__ = "teaching_plans"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_plan_id)
    owner_user_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    class_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("classes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    assessment_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("assessments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    chapter_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("chapters.id", ondelete="SET NULL"), nullable=True
    )
    topic_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True
    )
    recommendation_key: Mapped[str | None] = mapped_column(String(220), nullable=True, index=True)

    title: Mapped[str] = mapped_column(String(220), nullable=False)
    subject: Mapped[str] = mapped_column(String(120), nullable=False)
    grade: Mapped[str] = mapped_column(String(64), nullable=False)
    chapter_name: Mapped[str | None] = mapped_column(String(220), nullable=True)
    topic_name: Mapped[str] = mapped_column(String(220), nullable=False)
    language: Mapped[str] = mapped_column(String(8), nullable=False, default="en")
    mode: Mapped[str] = mapped_column(String(24), nullable=False, default="group")
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False, default="easy")
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=40)
    practice_question_count: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    syllabus_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")
    sections: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    teacher_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    classroom: Mapped[Classroom] = relationship("Classroom")
    linked_assessment: Mapped[Assessment | None] = relationship("Assessment")
    items: Mapped[list[TeachingPlanItem]] = relationship(
        "TeachingPlanItem",
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="TeachingPlanItem.step_order.asc()",
    )

    __table_args__ = (Index("ix_teaching_plans_class_status", "class_id", "status"),)


class TeachingPlanItem(Base):
    """Individual ordered lesson step or activity belonging to a TeachingPlan."""

    __tablename__ = "teaching_plan_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_item_id)
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("teaching_plans.id", ondelete="CASCADE"), nullable=False, index=True
    )
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    phase: Mapped[str] = mapped_column(String(40), nullable=False, default="explanation")
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=5)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    plan: Mapped[TeachingPlan] = relationship("TeachingPlan", back_populates="items")


class RecommendationState(Base):
    """Per-teacher acknowledgement/dismissal/planned state for explainable recommendations."""

    __tablename__ = "recommendation_states"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_rec_state_id)
    user_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    recommendation_key: Mapped[str] = mapped_column(String(220), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="acknowledged")
    linked_plan_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now)

    __table_args__ = (
        UniqueConstraint("user_id", "recommendation_key", name="uq_rec_state_user_key"),
    )
