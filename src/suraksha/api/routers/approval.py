"""Human decisions: the API used by the Slack bot, and the page opened from an approval email."""

from __future__ import annotations

import json
from html import escape
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.schema import ActionEvent, ReviewRequest
from ..models.action import ReviewDecision
from ..services.approval import record_decision, status_of
from ..services.mailer import verify_token

router = APIRouter()


@router.get("/api/v1/review/{review_id}/result")
async def review_result(review_id: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Polled by the SDK while it waits."""
    review = await db.get(ReviewRequest, review_id)
    if not review:
        raise HTTPException(status_code=404, detail="Review not found")
    return {"review_id": review_id, "status": status_of(review), "reviewer_id": review.reviewer_id}


@router.post("/api/v1/review/{review_id}/decide")
async def decide(review_id: str, body: ReviewDecision, db: AsyncSession = Depends(get_db)) -> dict:
    """Needs the approver key (see main.py)."""
    if not await record_decision(db, review_id, body.decision, body.reviewer_id):
        raise HTTPException(status_code=409, detail="Review is unknown, expired or already decided")
    return {"review_id": review_id, "status": body.decision}


def _page(body: str, status_code: int = 200) -> HTMLResponse:
    html = (
        '<!doctype html><html lang="en"><meta charset="utf-8"><title>Suraksha approval</title>'
        '<meta name="viewport" content="width=device-width">'
        "<style>body{font:16px system-ui;max-width:40rem;margin:3rem auto;padding:0 1rem}"
        "pre{background:#f4f4f4;padding:1rem;white-space:pre-wrap;overflow-wrap:anywhere}"
        "form{display:inline}button{font:inherit;padding:.5rem 1rem;margin-right:.5rem}</style>"
        f"{body}</html>"
    )
    headers = {
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    }
    return HTMLResponse(html, status_code=status_code, headers=headers)


@router.get("/approval/confirm")
async def approval_page(token: str, db: AsyncSession = Depends(get_db)) -> HTMLResponse:
    """Show the action. Opening the link decides nothing, because mail scanners open links too."""
    try:
        review_id, _ = verify_token(token)
    except ValueError as e:
        return _page(f"<h1>{escape(str(e))}</h1>", 400)
    review = await db.get(ReviewRequest, review_id)
    if not review or status_of(review) != "pending":
        return _page("<h1>This request is already decided or has expired</h1>", 409)
    event = await db.get(ActionEvent, review.action_event_id)
    buttons = "".join(
        f'<form method="post" action="?token={escape(token)}&amp;decision={value}"><button>{label}</button></form>'
        for value, label in (("approved", "Approve"), ("denied", "Deny"))
    )
    return _page(
        f"<h1>Allow this action?</h1><p>Agent <b>{escape(event.agent_id)}</b> wants to use "
        f"<b>{escape(event.tool_name)}</b>.</p><p>{escape(event.reason or '')} "
        f"(risk {event.risk_score:.2f})</p><pre>{escape(json.dumps(event.args_safe, indent=2))}</pre>{buttons}"
    )


@router.post("/approval/confirm")
async def approval_submit(
    token: str, decision: Literal["approved", "denied"], db: AsyncSession = Depends(get_db)
) -> HTMLResponse:
    try:
        review_id, reviewer = verify_token(token)
    except ValueError as e:
        return _page(f"<h1>{escape(str(e))}</h1>", 400)
    if not await record_decision(db, review_id, decision, f"email:{reviewer}"):
        return _page("<h1>This request is already decided or has expired</h1>", 409)
    return _page(f"<h1>The action was {decision}</h1>")
