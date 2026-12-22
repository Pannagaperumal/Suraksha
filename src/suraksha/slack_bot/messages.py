"""Slack message layouts."""

from __future__ import annotations

import json
from typing import Any

APPROVE = "suraksha_approve"
DENY = "suraksha_deny"


def _plain(text: str, limit: int = 2500) -> str:
    """Stop agent-written text from being read as Slack formatting, and say so when it is cut."""
    text = text if len(text) <= limit else text[:limit] + "\n[cut: open the audit log for the rest]"
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("`", "'")


def _button(label: str, style: str, action_id: str, review_id: str) -> dict[str, Any]:
    text = {"type": "plain_text", "text": label}
    return {"type": "button", "text": text, "style": style, "action_id": action_id, "value": review_id}


def build_request_blocks(review: Any, event: Any) -> list[dict[str, Any]]:
    details = (
        f"*An AI agent needs approval*\n*Agent:* `{_plain(event.agent_id)}`\n*Tool:* `{_plain(event.tool_name)}`\n"
        f"*Risk:* {event.risk_score:.2f}\n*Reason:* {_plain(event.reason or '')}"
    )
    args = f"```{_plain(json.dumps(event.args_safe, indent=2))}```"
    footer = f"Not allowed if nobody answers by {review.expires_at:%H:%M} UTC."
    buttons = [
        _button("Approve", "primary", APPROVE, review.id),
        _button("Deny", "danger", DENY, review.id),
    ]
    return [
        {"type": "section", "text": {"type": "mrkdwn", "text": details}},
        {"type": "section", "text": {"type": "mrkdwn", "text": args}},
        {"type": "context", "elements": [{"type": "mrkdwn", "text": footer}]},
        {"type": "actions", "elements": buttons},
    ]


def build_result_blocks(request_blocks: list[dict[str, Any]], outcome: str) -> list[dict[str, Any]]:
    """The original message with its buttons replaced by the outcome."""
    kept = [b for b in request_blocks if b["type"] == "section"]
    return [*kept, {"type": "context", "elements": [{"type": "mrkdwn", "text": outcome}]}]
