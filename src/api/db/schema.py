"""SQLAlchemy ORM table definitions."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    CheckConstraint,
    Float,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def _now() -> datetime:
    return datetime.utcnow()


class ActionEvent(Base):
    __tablename__ = "action_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    agent_id: Mapped[str] = mapped_column(Text, nullable=False)
    session_id: Mapped[str] = mapped_column(Text, nullable=False)
    tool_name: Mapped[str] = mapped_column(Text, nullable=False)
    args_hash: Mapped[str] = mapped_column(Text, nullable=False)
    args_safe: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    policy_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    decision: Mapped[str] = mapped_column(
        String(10),
        CheckConstraint("decision IN ('allow', 'block', 'review')"),
        nullable=False,
    )
    risk_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reviewer_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewer_action: Mapped[str | None] = mapped_column(
        String(10),
        CheckConstraint("reviewer_action IN ('approved', 'denied', 'timeout')"),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)

    __table_args__ = (
        Index("idx_action_events_agent", "agent_id", "created_at"),
        Index("idx_action_events_decision", "decision", "created_at"),
    )


class ReviewRequest(Base):
    """Tracks human-in-the-loop review requests."""

    __tablename__ = "review_requests"

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=lambda: str(uuid.uuid4()))
    action_event_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(
        String(10),
        CheckConstraint("status IN ('pending', 'approved', 'denied', 'timeout')"),
        default="pending",
        nullable=False,
    )
    reviewer_id: Mapped[str | None] = mapped_column(Text, nullable=True)
    slack_ts: Mapped[str | None] = mapped_column(Text, nullable=True)  # Slack message timestamp
    slack_channel: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(default=_now)
    decided_at: Mapped[datetime | None] = mapped_column(nullable=True)
