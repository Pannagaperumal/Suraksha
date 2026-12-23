"""Approval emails with a signed link that expires."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import smtplib
import time
from email.message import EmailMessage

from ..keys import approver_key

logger = logging.getLogger("suraksha.mailer")


def _sign(payload: str) -> str:
    return hmac.new(approver_key().encode(), f"approval-link:{payload}".encode(), hashlib.sha256).hexdigest()


def make_token(review_id: str, reviewer: str = "email", expires_in: int = 300) -> str:
    data = json.dumps([review_id, reviewer, int(time.time()) + expires_in])
    payload = base64.urlsafe_b64encode(data.encode()).decode()
    return f"{payload}.{_sign(payload)}"


def verify_token(token: str) -> tuple[str, str]:
    """Return (review_id, reviewer). Raises ValueError if the link was changed or has expired."""
    payload, _, signature = token.partition(".")
    if not hmac.compare_digest(signature.encode(), _sign(payload).encode()):
        raise ValueError("This link is not valid")
    review_id, reviewer, expires = json.loads(base64.urlsafe_b64decode(payload))
    if expires <= time.time():
        raise ValueError("This link has expired")
    return review_id, reviewer


def send_approval_email(review_id: str, tool_name: str, reason: str, expires_in: int = 300) -> None:
    """Email the approver. If this fails the review simply times out, which means no."""
    to = os.getenv("APPROVAL_EMAIL_TO")
    if not to:
        return
    base = os.getenv("SURAKSHA_PUBLIC_URL", "http://localhost:8000").rstrip("/")
    message = EmailMessage()
    message["From"] = os.getenv("MAIL_FROM", "suraksha@localhost")
    message["To"] = to
    message["Subject"] = "Approval needed for an AI agent action"
    message.set_content(
        f"Tool: {tool_name}\nReason: {reason}\n\nReview the details and decide:\n"
        f"{base}/approval/confirm?token={make_token(review_id, to, expires_in)}\n\n"
        "If you do nothing, the action is not allowed.\n"
    )
    try:
        with smtplib.SMTP(os.getenv("SMTP_HOST", "localhost"), int(os.getenv("SMTP_PORT", "587")), timeout=10) as smtp:
            if os.getenv("SMTP_USER"):
                smtp.starttls()
                smtp.login(os.environ["SMTP_USER"], os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(message)
    except (OSError, smtplib.SMTPException):
        logger.exception("Could not send approval email for %s", review_id)
