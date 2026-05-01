"""Router for handling email approval callbacks."""
from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from ..services import mailer as mailer_svc
from ..services import approval as approval_svc
from ..db.database import get_db
from ..db.schema import ReviewRequest

logger = logging.getLogger("suraksha.approval.router")
router = APIRouter()


@router.get("/approval/confirm")
async def confirm_approval(token: str, db: AsyncSession = Depends(get_db)) -> JSONResponse:
    """Verify signed token and mark the corresponding review request approved."""
    try:
        review_id, exp = mailer_svc.verify_token(token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    # Update in-memory store (POC)
    approval_svc.record_decision(review_id, "approved", reviewer_id="email_user")

    # Update DB row if present
    try:
        review = await db.get(ReviewRequest, review_id)
        if review:
            review.status = "approved"
            review.reviewer_id = "email_user"
            from datetime import datetime

            review.decided_at = datetime.utcnow()
            db.add(review)
            await db.commit()
    except Exception:
        logger.exception("Failed to update ReviewRequest in DB; proceeding anyway.")

    return JSONResponse(status_code=200, content={"status": "approved", "review_id": review_id})
