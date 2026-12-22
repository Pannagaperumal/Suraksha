"""SQLAlchemy ORM table definitions."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import JSON, CheckConstraint, Float, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def now() -> datetime:
    """Current UTC time without a timezone, as stored in the database."""
    return datetime.now(UTC).replace(tzinfo=None)


class ActionEvent(Base):
    """One evaluated action. Written before the agent gets its answer."""

    __tablename__ = "action_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    agent_id: Mapped[str] = mapped_column(Text)
    session_id: Mapped[str] = mapped_column(Text)
    tool_name: Mapped[str] = mapped_column(Text)
    args_hash: Mapped[str] = mapped_column(Text)
    args_safe: Mapped[dict | None] = mapped_column(JSON().with_variant(JSONB, "postgresql"))
    policy_name: Mapped[str | None] = mapped_column(Text)
    decision: Mapped[str] = mapped_column(String(10), CheckConstraint("decision IN ('allow', 'block', 'review')"))
    risk_score: Mapped[float | None] = mapped_column(Float)
    latency_ms: Mapped[int | None] = mapped_column(Integer)
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=now)

    __table_args__ = (
        Index("idx_action_events_agent", "agent_id", "created_at"),
        Index("idx_action_events_decision", "decision", "created_at"),
    )


class ReviewRequest(Base):
    """A question to a person about one action."""

    __tablename__ = "review_requests"

    id: Mapped[str] = mapped_column(Text, primary_key=True, default=lambda: str(uuid.uuid4()))
    action_event_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("action_events.id"))
    status: Mapped[str] = mapped_column(
        String(10), CheckConstraint("status IN ('pending', 'approved', 'denied')"), default="pending"
    )
    reviewer_id: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=now)
    expires_at: Mapped[datetime] = mapped_column()
    decided_at: Mapped[datetime | None] = mapped_column()
