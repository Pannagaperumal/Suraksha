"""Simple mailer interface for approval notifications.

This module provides a pluggable send_approval_email function used by the approval
service. In production you should replace or extend this to integrate with a
real email service or Gmail API. For tests this module can be mocked.
"""
from __future__ import annotations

import logging
import os
from typing import Any

logger = logging.getLogger("suraksha.mailer")


def send_approval_email(*, review_id: str, to_email: str, subject: str, body: str) -> None:
    """Send an approval email. This default implementation simply logs the email.

    Keep the function synchronous to make it easy to mock in tests. If async
    sending is required, replace this function with an async implementation.
    """
    smtp_user = os.getenv("EMAIL_SMTP_USER")
    smtp_host = os.getenv("EMAIL_SMTP_HOST")

    # Minimal POC: log the email instead of sending. Tests will mock this function.
    logger.info("[Suraksha Mailer] Would send approval email to %s (review=%s)", to_email, review_id)
    logger.debug("Subject: %s\nBody:\n%s", subject, body)

    # In production, integrate with smtplib / a third-party email provider here.
