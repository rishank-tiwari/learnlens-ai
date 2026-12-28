"""Persistent teacher acknowledgement/dismissal state for rules-based analytics indicators."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_state_id() -> str:
    return f"ind-{uuid4()}"


class AnalyticsIndicatorState(Base):
    """Stores a teacher's acknowledgement/dismissal decision (never duplicate metrics)."""

    __tablename__ = "analytics_indicator_states"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=_new_state_id)
    user_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    indicator_key: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="acknowledged")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utc_now, onupdate=_utc_now
    )

    __table_args__ = (
        UniqueConstraint("user_id", "indicator_key", name="uq_indicator_state_user_key"),
    )
