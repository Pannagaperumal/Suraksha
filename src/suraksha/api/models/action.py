"""Pydantic models for the HTTP API."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ActionRequest(BaseModel):
    """Payload received at POST /api/v1/evaluate."""

    agent_id: str
    session_id: str
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    # Lets the caller ask for more caution, never less.
    require_approval_above_risk: float | None = None


class EvaluationResponse(BaseModel):
    """Response returned by POST /api/v1/evaluate."""

    decision: Literal["ALLOW", "BLOCK", "REVIEW"]
    reason: str
    risk_score: float
    policy_matched: str | None = None
    review_id: str | None = None
    review_timeout_seconds: int | None = None
    latency_ms: int


class ReviewDecision(BaseModel):
    """Payload received at POST /api/v1/review/{id}/decide."""

    decision: Literal["approved", "denied"]
    reviewer_id: str = Field(min_length=1)
