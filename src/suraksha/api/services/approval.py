"""Human approvals, stored in the database so they survive a restart."""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from ...slack_bot.messages import build_request_blocks
from ..db.schema import ActionEvent, ReviewRequest, now

logger = logging.getLogger("suraksha.approval")


async def record_decision(db: AsyncSession, review_id: str, decision: str, reviewer_id: str) -> bool:
    """Decide a review once. Returns False if it is unknown, expired or already decided."""
    result = await db.execute(
        update(ReviewRequest)
        .where(
            ReviewRequest.id == review_id,
            ReviewRequest.status == "pending",
            ReviewRequest.expires_at > now(),
        )
        .values(status=decision, reviewer_id=reviewer_id, decided_at=now())
    )
    await db.commit()
    return result.rowcount == 1


def status_of(review: ReviewRequest) -> str:
    if review.status == "pending" and review.expires_at <= now():
        return "timeout"
    return review.status


async def post_slack_request(review: ReviewRequest, event: ActionEvent, channel: str | None) -> None:
    """Ask in Slack. If this fails the review simply times out, which means no."""
    token = os.getenv("SLACK_BOT_TOKEN")
    if not token:
        return
    payload: dict[str, Any] = {
        "channel": channel or os.getenv("SLACK_DEFAULT_CHANNEL", "#ai-approvals"),
        "text": f"Approval needed: {event.tool_name}",
        "blocks": build_request_blocks(review, event),
    }
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {token}"},
                json=payload,
            )
        if not response.json().get("ok"):
            logger.error("Slack refused the approval request %s: %s", review.id, response.json().get("error"))
    except (httpx.HTTPError, ValueError):
        logger.exception("Could not send approval request %s to Slack", review.id)
