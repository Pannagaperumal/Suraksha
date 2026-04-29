"""Approval service — Celery task that posts to Slack and waits for human decision."""

from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any

logger = logging.getLogger("suraksha.approval")

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_DEFAULT_CHANNEL = os.getenv("SLACK_DEFAULT_CHANNEL", "#ai-approvals")

# In-memory store for POC (replace with Redis/DB in production)
_review_store: dict[str, dict[str, Any]] = {}


def create_review(
    action_event_id: str,
    agent_id: str,
    session_id: str,
    tool_name: str,
    args: dict[str, Any],
    risk_score: float,
    reason: str,
    notify_channel: str | None = None,
) -> str:
    """Create a pending review record and return the review_id."""
    review_id = str(uuid.uuid4())
    _review_store[review_id] = {
        "review_id": review_id,
        "action_event_id": action_event_id,
        "agent_id": agent_id,
        "session_id": session_id,
        "tool_name": tool_name,
        "args": args,
        "risk_score": risk_score,
        "reason": reason,
        "notify_channel": notify_channel or SLACK_DEFAULT_CHANNEL,
        "status": "pending",
        "reviewer_id": None,
        "decided_at": None,
        "created_at": datetime.utcnow().isoformat(),
    }
    return review_id


def get_review(review_id: str) -> dict[str, Any] | None:
    return _review_store.get(review_id)


def record_decision(review_id: str, decision: str, reviewer_id: str | None = None) -> bool:
    """Update a review record with approved/denied/timeout."""
    review = _review_store.get(review_id)
    if not review:
        return False
    review["status"] = decision
    review["reviewer_id"] = reviewer_id
    review["decided_at"] = datetime.utcnow().isoformat()
    return True


async def post_slack_approval_request(
    review_id: str,
    agent_id: str,
    session_id: str,
    tool_name: str,
    args: dict[str, Any],
    risk_score: float,
    reason: str,
    channel: str,
) -> None:
    """Post an approval request to Slack (async version for FastAPI background tasks)."""
    if not SLACK_BOT_TOKEN:
        # Fallback to terminal prompt for POC
        logger.info("[Suraksha] No Slack token; using terminal prompt for approval.")
        print(f"\n🔍 Action requires approval\nAgent: {agent_id}\nTool: {tool_name}\nArgs: {args}\nRisk: {risk_score:.2f}\nReason: {reason}\nSession: {session_id}\n")
        decision = input("Approve? (y/n): ").strip().lower()
        if decision == "y":
            record_decision(review_id, "approved", reviewer_id="terminal_user")
        else:
            record_decision(review_id, "denied", reviewer_id="terminal_user")
        return


    try:
        import httpx

        args_preview = ", ".join(f"{k}={v}" for k, v in list(args.items())[:5])
        now_str = datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC")

        blocks = [
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"🔍 *Action requires approval*\n\n"
                        f"*Agent:*    `{agent_id}`\n"
                        f"*Tool:*     `{tool_name}`\n"
                        f"*Args:*     `{args_preview}`\n"
                        f"*Risk:*     `{risk_score:.2f} / 1.0`\n"
                        f"*Reason:*   {reason}\n"
                        f"*Session:*  `{session_id}`\n"
                        f"*Time:*     {now_str}\n\n"
                        f"⏱ Auto-denied in 5 minutes if no action."
                    ),
                },
            },
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "✅ Approve"},
                        "style": "primary",
                        "action_id": "approve_action",
                        "value": review_id,
                    },
                    {
                        "type": "button",
                        "text": {"type": "plain_text", "text": "❌ Deny"},
                        "style": "danger",
                        "action_id": "deny_action",
                        "value": review_id,
                    },
                ],
            },
        ]

        async with httpx.AsyncClient() as client:
            # For DMs, need to open conversation first
            if channel.startswith("@"):
                # Open DM conversation
                conv_resp = await client.post(
                    "https://slack.com/api/conversations.open",
                    headers={"Authorization": f"Bearer {SLACK_BOT_TOKEN}"},
                    json={"users": channel[1:]},  # Remove @ prefix
                )
                conv_data = conv_resp.json()
                if conv_data.get("ok"):
                    channel = conv_data["channel"]["id"]
                else:
                    logger.error("[Suraksha] Failed to open DM: %s", conv_data.get("error"))
                    return
            
            resp = await client.post(
                "https://slack.com/api/chat.postMessage",
                headers={"Authorization": f"Bearer {SLACK_BOT_TOKEN}"},
                json={"channel": channel, "blocks": blocks},
            )
            data = resp.json()
            if not data.get("ok"):
                logger.error("[Suraksha] Slack post failed: %s", data.get("error"))

    except Exception as exc:
        logger.exception("[Suraksha] Failed to post Slack approval: %s", exc)
