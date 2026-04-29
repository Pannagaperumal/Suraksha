"""
Suraksha Slack Bot — Bolt SDK app.

Handles approve / deny button interactions from reviewers.

Run:
    python -m slack-bot.bot

Required env vars:
    SLACK_BOT_TOKEN       xoxb-...
    SLACK_SIGNING_SECRET  from Slack App settings
    SURAKSHA_API_URL      http://api:8000
    SURAKSHA_API_KEY      dev-key
"""

from __future__ import annotations

import logging
import os

from .messages import build_result_blocks

logger = logging.getLogger("suraksha.slack-bot")

SLACK_BOT_TOKEN = os.getenv("SLACK_BOT_TOKEN", "")
SLACK_SIGNING_SECRET = os.getenv("SLACK_SIGNING_SECRET", "")
SURAKSHA_API_URL = os.getenv("SURAKSHA_API_URL", "http://localhost:8000")
SURAKSHA_API_KEY = os.getenv("SURAKSHA_API_KEY", "dev-key")

try:
    from slack_bolt import App
    from slack_bolt.adapter.socket_mode import SocketModeHandler
    BOLT_AVAILABLE = True
except ImportError:
    BOLT_AVAILABLE = False
    logger.warning("slack_bolt not installed — bot will not start.")


def _record_decision(review_id: str, decision: str, reviewer_id: str) -> bool:
    """Call the Suraksha API to record the human decision."""
    import httpx
    try:
        resp = httpx.post(
            f"{SURAKSHA_API_URL}/api/v1/review/{review_id}/decide",
            json={"decision": decision, "reviewer_id": reviewer_id},
            headers={"X-API-Key": SURAKSHA_API_KEY},
            timeout=5,
        )
        return resp.status_code == 200
    except Exception as exc:
        logger.error("Failed to record decision for review %s: %s", review_id, exc)
        return False


def create_app() -> "App":
    if not BOLT_AVAILABLE:
        raise RuntimeError("slack_bolt is required: pip install slack-bolt")

    app = App(token=SLACK_BOT_TOKEN, signing_secret=SLACK_SIGNING_SECRET)

    @app.action("suraksha_approve")
    def handle_approve(ack, body, client):
        ack()
        review_id = body["actions"][0]["value"]
        reviewer = body["user"]["username"]
        tool_name = _extract_tool_from_body(body)

        _record_decision(review_id, "approved", reviewer)

        client.chat_update(
            channel=body["container"]["channel_id"],
            ts=body["container"]["message_ts"],
            blocks=build_result_blocks(review_id, tool_name, "approved", reviewer),
            text=f"✅ Approved by {reviewer}",
        )
        logger.info("Review %s approved by %s", review_id, reviewer)

    @app.action("suraksha_deny")
    def handle_deny(ack, body, client):
        ack()
        review_id = body["actions"][0]["value"]
        reviewer = body["user"]["username"]
        tool_name = _extract_tool_from_body(body)

        _record_decision(review_id, "denied", reviewer)

        client.chat_update(
            channel=body["container"]["channel_id"],
            ts=body["container"]["message_ts"],
            blocks=build_result_blocks(review_id, tool_name, "denied", reviewer),
            text=f"❌ Denied by {reviewer}",
        )
        logger.info("Review %s denied by %s", review_id, reviewer)

    return app


def _extract_tool_from_body(body: dict) -> str:
    """Best-effort extraction of tool name from Slack message body."""
    try:
        for block in body.get("message", {}).get("blocks", []):
            for field in block.get("fields", []):
                text = field.get("text", "")
                if "*Tool:*" in text:
                    return text.split("`")[1]
    except Exception:
        pass
    return "unknown_tool"


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    if not BOLT_AVAILABLE:
        raise SystemExit("Install slack-bolt first: pip install slack-bolt")
    bolt_app = create_app()
    # Socket Mode requires SLACK_APP_TOKEN (xapp-...)
    app_token = os.getenv("SLACK_APP_TOKEN", "")
    if app_token:
        handler = SocketModeHandler(bolt_app, app_token)
        handler.start()
    else:
        bolt_app.start(port=int(os.getenv("PORT", "3000")))
