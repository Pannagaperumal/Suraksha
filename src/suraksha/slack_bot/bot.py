"""Slack bot for the Approve and Deny buttons. Needs: pip install suraksha[slack]

    python -m suraksha.slack_bot.bot

Environment: SLACK_BOT_TOKEN, SLACK_APP_TOKEN (Socket Mode), SURAKSHA_API_URL, SURAKSHA_APPROVER_KEY.
Anyone who can see the channel can approve, so keep it private to your reviewers.
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

from .messages import APPROVE, DENY, build_result_blocks

logger = logging.getLogger("suraksha.slack-bot")


def record_decision(review_id: str, decision: str, reviewer: str) -> str:
    """Send the decision to the control plane and return what to show in Slack."""
    url = os.getenv("SURAKSHA_API_URL", "http://localhost:8000").rstrip("/")
    try:
        response = httpx.post(
            f"{url}/api/v1/review/{review_id}/decide",
            json={"decision": decision, "reviewer_id": f"slack:{reviewer}"},
            headers={"X-API-Key": os.getenv("SURAKSHA_APPROVER_KEY", "")},
            timeout=5,
        )
    except httpx.HTTPError:
        logger.exception("Could not record the decision for %s", review_id)
        return ":warning: Not recorded: the control plane did not answer"
    if response.status_code == 409:
        return ":warning: Not recorded: already decided or expired"
    if response.is_error:
        logger.error("Decision for %s refused: %s", review_id, response.status_code)
        return ":warning: Not recorded: the control plane refused it"
    return f"{decision.capitalize()} by {reviewer}"


def handle(decision: str, body: dict[str, Any], client: Any) -> None:
    outcome = record_decision(body["actions"][0]["value"], decision, body["user"]["username"])
    client.chat_update(
        channel=body["container"]["channel_id"],
        ts=body["container"]["message_ts"],
        blocks=build_result_blocks(body["message"]["blocks"], outcome),
        text=outcome,
    )


def main() -> None:
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler

    logging.basicConfig(level=logging.INFO)
    app = App(token=os.environ["SLACK_BOT_TOKEN"])

    @app.action(APPROVE)
    def approve(ack, body, client):
        ack()
        handle("approved", body, client)

    @app.action(DENY)
    def deny(ack, body, client):
        ack()
        handle("denied", body, client)

    SocketModeHandler(app, os.environ["SLACK_APP_TOKEN"]).start()


if __name__ == "__main__":
    main()
