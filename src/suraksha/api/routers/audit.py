"""GET /api/v1/audit — paginated audit log."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.schema import ActionEvent, ReviewRequest
from ..services.approval import status_of

router = APIRouter()


def _serialize(event: ActionEvent, review: ReviewRequest | None) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "agent_id": event.agent_id,
        "session_id": event.session_id,
        "tool_name": event.tool_name,
        "args_hash": event.args_hash,
        "args": event.args_safe,
        "policy_name": event.policy_name,
        "decision": event.decision,
        "risk_score": event.risk_score,
        "latency_ms": event.latency_ms,
        "reason": event.reason,
        "review_id": review.id if review else None,
        "reviewer_id": review.reviewer_id if review else None,
        "reviewer_action": status_of(review) if review else None,
        "created_at": event.created_at.isoformat() if event.created_at else None,
    }


@router.get("/audit")
async def list_audit_events(
    agent_id: str | None = Query(None),
    decision: str | None = Query(None),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
) -> dict:
    stmt = select(ActionEvent, ReviewRequest).outerjoin(ReviewRequest).order_by(desc(ActionEvent.created_at))
    if agent_id:
        stmt = stmt.where(ActionEvent.agent_id == agent_id)
    if decision:
        stmt = stmt.where(ActionEvent.decision == decision.lower())
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    rows = result.all()
    return {"events": [_serialize(event, review) for event, review in rows], "count": len(rows)}
