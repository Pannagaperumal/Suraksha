import os
import time
import smtplib
from email.parser import BytesParser

import pytest
from fastapi.testclient import TestClient

# Ensure test DB uses sqlite file so startup creates tables without needing postgres
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./test_suraksha.db")
from src.suraksha.api.main import app
from src.suraksha.api.services import mailer as mailer_svc
from src.suraksha.api.services import approval as approval_svc

client = TestClient(app)


def test_token_make_verify():
    token = mailer_svc.make_token("rev-123", expires_in=2)
    rid, exp = mailer_svc.verify_token(token)
    assert rid == "rev-123"
    # expired
    token2 = mailer_svc.make_token("rev-456", expires_in=1)
    time.sleep(2)
    with pytest.raises(ValueError):
        mailer_svc.verify_token(token2)


class DummySMTP:
    def __init__(self, host, port):
        self.host = host
        self.port = port
        self.sent = []
    def starttls(self):
        pass
    def login(self, user, pw):
        pass
    def send_message(self, msg):
        self.sent.append(msg)
    def quit(self):
        pass


def test_send_email_contains_link(monkeypatch):
    dummy = DummySMTP("smtp.example", 587)
    monkeypatch.setattr(smtplib, "SMTP", lambda host, port: dummy)
    os.environ["SMTP_HOST"] = "smtp.example"
    os.environ["SMTP_PORT"] = "587"
    os.environ["MAIL_FROM"] = "no-reply@example.com"
    token = mailer_svc.make_token("rev-abc", expires_in=60)
    # Call send_approval_email which will use our DummySMTP
    mailer_svc.send_approval_email("rev-abc", "user@gmail.com")
    # DummySMTP captured message
    assert len(dummy.sent) == 1
    sent = dummy.sent[0]
    raw = sent.as_string()
    assert "/approval/confirm?token=" in raw


def test_callback_marks_review():
    # create in-memory review
    rid = approval_svc.create_review("evt1", "agent", "sess", "tool", {"a":1}, 0.7, "reason")
    token = mailer_svc.make_token(rid, expires_in=60)
    resp = client.get(f"/approval/confirm?token={token}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "approved"
    review = approval_svc.get_review(rid)
    assert review and review["status"] == "approved"
