import asyncio
import types

import pytest

from suraksha.api.services import approval as approval_svc
from suraksha.sdk import guard
from suraksha.sdk.exceptions import SurakshaTimeoutError


@pytest.mark.asyncio
async def test_email_sent_when_env_set(monkeypatch):
    calls = {}

    async def _call_post():
        # set up env var
        monkeypatch.setenv("EMAIL_APPROVAL_ADDRESS", "approver@example.com")

        # monkeypatch mailer send function
        def fake_send(review_id: str, to_email: str, subject: str, body: str):
            calls['called'] = True
            calls['review_id'] = review_id
            calls['to_email'] = to_email

        # inject fake send into mailer module
        monkeypatch.setattr('suraksha.api.services.mailer.send_approval_email', fake_send)

        # call the approval notifier
        await approval_svc.post_slack_approval_request(
            review_id="r-123",
            agent_id="agent-x",
            session_id="s-1",
            tool_name="dangerous_tool",
            args={"foo": "bar"},
            risk_score=0.8,
            reason="Test reason",
            channel="#ai-approvals",
        )

    await _call_post()

    assert calls.get('called') is True
    assert calls.get('review_id') == 'r-123'
    assert calls.get('to_email') == 'approver@example.com'


@pytest.mark.asyncio
async def test_poll_for_approval_resumes_on_approved(monkeypatch):
    # Create a fake client with get_approval_result returning pending then approved
    seq = [ {"status": "pending"}, {"status": "approved"} ]

    async def fake_get(review_id: str):
        return seq.pop(0)

    client = types.SimpleNamespace(get_approval_result=fake_get)

    # Make polling aggressive for test speed
    monkeypatch.setattr(guard, 'REVIEW_POLL_INTERVAL', 0.01)
    monkeypatch.setattr(guard, 'REVIEW_MAX_WAIT', 1.0)

    status = await guard._poll_for_approval(client, "r-abc")
    assert status == 'approved'


@pytest.mark.asyncio
async def test_poll_for_approval_times_out(monkeypatch):
    async def always_pending(review_id: str):
        return {"status": "pending"}

    client = types.SimpleNamespace(get_approval_result=always_pending)

    monkeypatch.setattr(guard, 'REVIEW_POLL_INTERVAL', 0.01)
    monkeypatch.setattr(guard, 'REVIEW_MAX_WAIT', 0.03)

    with pytest.raises(SurakshaTimeoutError):
        await guard._poll_for_approval(client, "r-timeout")
