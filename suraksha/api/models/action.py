"""Pydantic models for action events and policy decisions."""

from __future__ import annotations

from typing import Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ActionRequest(BaseModel):
    """Payload received at POST /api/v1/evaluate."""

    agent_id: str
    session_id: str
    tool_name: str
    args: dict[str, Any] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)


class EvaluationResponse(BaseModel):
    """Response returned by POST /api/v1/evaluate."""

    decision: Literal["ALLOW", "BLOCK", "REVIEW"]
    reason: str
    risk_score: float
    policy_matched: str | None = None
    review_id: str | None = None
    latency_ms: int


class ReviewResult(BaseModel):
    """Stored result of a human approval/denial."""

    review_id: str
    status: Literal["pending", "approved", "denied", "timeout"]
    reviewer_id: str | None = None
    decided_at: str | None = None
