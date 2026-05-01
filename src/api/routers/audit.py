"""GET /api/v1/audit — paginated audit log."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.schema import ActionEvent

router = APIRouter()


def _serialize(event: ActionEvent) -> dict[str, Any]:
    return {
        "id": str(event.id),
        "agent_id": event.agent_id,
        "session_id": event.session_id,
        "tool_name": event.tool_name,
        "args_hash": event.args_hash,
        "policy_name": event.policy_name,
        "decision": event.decision,
        "risk_score": event.risk_score,
        "latency_ms": event.latency_ms,
        "reason": event.reason,
        "reviewer_id": event.reviewer_id,
        "reviewer_action": event.reviewer_action,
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
    stmt = select(ActionEvent).order_by(desc(ActionEvent.created_at))
    if agent_id:
        stmt = stmt.where(ActionEvent.agent_id == agent_id)
    if decision:
        stmt = stmt.where(ActionEvent.decision == decision.lower())
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    events = result.scalars().all()
    return {"events": [_serialize(e) for e in events], "count": len(events)}
