from datetime import timedelta

import httpx
import pytest
from conftest import AGENT, APPROVER

from suraksha.api import keys
from suraksha.api.db import schema
from suraksha.api.routers.evaluate import _hide_secrets
from suraksha.api.services import approval, mailer, opa, policies

CHARGE = {"amount": 900}


def decide(api, review_id, decision="approved", headers=APPROVER):
    body = {"decision": decision, "reviewer_id": "maya"}
    return api.post(f"/api/v1/review/{review_id}/decide", json=body, headers=headers).status_code


def status(api, review_id):
    return api.get(f"/api/v1/review/{review_id}/result", headers=AGENT).json()["status"]


# Decisions


@pytest.mark.parametrize(
    "tool, args, expected",
    [
        ("read_file", {"path": "notes.txt"}, "ALLOW"),
        ("database_query", {"query": "SELECT name FROM users"}, "ALLOW"),
        ("database_query", {"query": "DROP TABLE users"}, "BLOCK"),
        ("database_query", {"query": "  /* hi */ delete from users"}, "BLOCK"),
        ("database_query", {"query": "SELECT 1; TRUNCATE users"}, "BLOCK"),
        ("database_query", {"input": "DROP TABLE users"}, "BLOCK"),
        ("database_query", {"query": "UPDATE users SET role='admin'"}, "REVIEW"),
        ("database_query", {"query": "GRANT ALL ON users TO bob"}, "REVIEW"),
        ("stripe_charge", {"amount": 501}, "REVIEW"),
        ("stripe_charge", {"total": 501}, "REVIEW"),
        ("stripe_charge", {"amount": "1,000,000"}, "REVIEW"),
        ("stripe_charge", {"amount": 20}, "ALLOW"),
    ],
)
def test_default_policies(evaluate, tool, args, expected):
    assert evaluate(tool, args)["decision"] == expected


def test_risk_score_applies_when_no_policy_matches(evaluate):
    args = {"note": "UPDATE x", "count": 5000}
    assert evaluate("wipe_delete", args, context={"environment": "production"})["decision"] == "BLOCK"


def test_caller_can_only_ask_for_more_caution(evaluate):
    assert evaluate(require_approval_above_risk=0)["decision"] == "REVIEW"
    assert evaluate("database_query", {"query": "DROP x"}, require_approval_above_risk=1)["decision"] == "BLOCK"


# Policy files


def write(tmp_path, monkeypatch, text, name="p.yaml"):
    (tmp_path / name).write_text(text)
    monkeypatch.setenv("POLICIES_DIR", str(tmp_path))


RULE = "policies: [{name: n, rules: [{if: {tool: t}, action: %s}]}]"


def test_external_policies_are_enforced_and_reloaded(tmp_path, monkeypatch, evaluate):
    write(tmp_path, monkeypatch, RULE % "BLOCK")
    assert evaluate("t")["decision"] == "BLOCK"
    write(tmp_path, monkeypatch, RULE % "ALLOW")
    assert evaluate("t")["decision"] == "ALLOW"
    write(tmp_path, monkeypatch, RULE % "REVIEW", "z.yaml")
    assert evaluate("t")["decision"] == "REVIEW", "the strictest file must win"
    write(tmp_path, monkeypatch, "policies: [", "broken.yaml")
    assert evaluate("anything")["decision"] == "BLOCK", "broken policies must not mean no policies"


@pytest.mark.parametrize(
    "text",
    [
        "",
        "policies: []",
        "policies: [{name: n, rules: [{iff: {tool: t}, action: ALLOW}]}]",
        "policies: [{name: n, rules: [{if: {}, action: ALLOW}]}]",
        "policies: [{name: n, rules: [{if: {tool: '*'}, action: ALLOW}]}]",
        "policies: [{name: n, rules: [{if: {tools: t}, action: BLOCK}]}]",
        "policies: [{name: n, rules: [{if: {args_match: {q_pattern: '('}}, action: BLOCK}]}]",
        RULE % "PERMIT",
    ],
)
def test_wrong_policy_files_are_errors(tmp_path, monkeypatch, text):
    write(tmp_path, monkeypatch, text)
    with pytest.raises(policies.PolicyError):
        policies.load_policies()


def test_a_missing_field_only_matters_for_a_named_tool(tmp_path, monkeypatch, evaluate):
    rule = "policies: [{name: n, rules: [{if: {%s args_match: {q_pattern: x}}, action: %s}]}]"
    write(tmp_path, monkeypatch, rule % ("", "BLOCK"))
    assert evaluate("t")["decision"] == "ALLOW", "a rule for every tool must not block tools without the field"
    write(tmp_path, monkeypatch, rule % ("tool: wipe_delete,", "ALLOW"))
    args = {"note": "UPDATE", "count": 5000}
    assert evaluate("wipe_delete", args, context={"environment": "production"})["decision"] == "BLOCK"


def test_built_in_policies_stay_on(tmp_path, monkeypatch, evaluate):
    write(tmp_path, monkeypatch, "policies: [{name: n, rules: [{if: {tool: database_query}, action: ALLOW}]}]")
    assert evaluate("database_query", {"query": "DROP x"})["decision"] == "BLOCK"


def test_only_secrets_are_hidden():
    hidden = ["password", "apiKey", "api-key", "auth_token", "accessToken", "card_number", "pin", "PIN", "X-Api-Key"]
    shown = ["shipping_address", "keyword", "max_tokens", "monkey", "query"]
    result = _hide_secrets({"list": [dict.fromkeys(hidden + shown, "x")]})["list"][0]
    assert [k for k, v in result.items() if v == "***"] == hidden


def test_missing_policy_folder_is_an_error(monkeypatch):
    monkeypatch.setenv("POLICIES_DIR", "/does/not/exist")
    with pytest.raises(policies.PolicyError):
        policies.load_policies()


def test_policies_shipped_in_the_repo(monkeypatch, evaluate):
    monkeypatch.setenv("POLICIES_DIR", "config/policies")
    assert evaluate("read_file", {"path": "/etc/passwd"})["decision"] == "BLOCK"
    assert evaluate("read_file", {"path": "/srv/server.pem"})["decision"] == "BLOCK"
    assert evaluate("execute_code", {"language": "shell"})["decision"] == "REVIEW"


# OPA


@pytest.mark.parametrize(
    "answer, expected",
    [
        ({"result": {"decision": "ALLOW"}}, "ALLOW"),
        ({"result": {"decision": "REVIEW"}}, "REVIEW"),
        ({}, "BLOCK"),
        ({"result": {"decision": "yes"}}, "BLOCK"),
        (httpx.ConnectError("down"), "BLOCK"),
    ],
)
def test_opa_answers(monkeypatch, evaluate, answer, expected):
    async def post(self, url, json):
        if isinstance(answer, Exception):
            raise answer
        return httpx.Response(200, json=answer, request=httpx.Request("POST", url))

    monkeypatch.setenv("SURAKSHA_OPA_URL", "http://opa")
    monkeypatch.setattr(opa.httpx.AsyncClient, "post", post)
    assert evaluate()["decision"] == expected
    assert evaluate("database_query", {"query": "DROP x"})["decision"] == "BLOCK", "OPA can't loosen a policy"


# Keys


def test_keys(api, evaluate):
    assert api.post("/api/v1/evaluate", json={}).status_code == 401
    assert api.get("/api/v1/audit", headers=AGENT).status_code == 401
    review_id = evaluate("stripe_charge", CHARGE)["review_id"]
    assert decide(api, review_id, headers=AGENT) == 401, "an agent must not approve its own action"
    assert status(api, review_id) == "pending"


@pytest.mark.parametrize("agent, approver", [("", "x"), ("x", ""), ("dev-key", "x"), ("same", "same")])
def test_unsafe_keys_stop_startup(monkeypatch, agent, approver):
    monkeypatch.setenv("SURAKSHA_API_KEY", agent)
    monkeypatch.setenv("SURAKSHA_APPROVER_KEY", approver)
    with pytest.raises(RuntimeError):
        keys.check_keys()


# Reviews and audit


def test_review_is_decided_once(api, evaluate):
    review_id = evaluate("stripe_charge", CHARGE)["review_id"]
    assert decide(api, review_id, "denied") == 200
    assert decide(api, review_id, "approved") == 409
    assert status(api, review_id) == "denied"
    event = api.get("/api/v1/audit", headers=APPROVER).json()["events"][0]
    assert (event["reviewer_id"], event["reviewer_action"]) == ("maya", "denied")


def test_expired_review_can_not_be_approved(api, evaluate, monkeypatch):
    review_id = evaluate("stripe_charge", CHARGE)["review_id"]
    later = schema.now() + timedelta(hours=1)
    monkeypatch.setattr(approval, "now", lambda: later)
    assert status(api, review_id) == "timeout"
    assert decide(api, review_id) == 409


def test_no_answer_without_an_audit_record(api, monkeypatch):
    from sqlalchemy.exc import OperationalError
    from sqlalchemy.ext.asyncio import AsyncSession

    async def commit(self):
        raise OperationalError("insert", {}, Exception("database is down"))

    monkeypatch.setattr(AsyncSession, "commit", commit)
    body = {"agent_id": "a", "session_id": "s", "tool_name": "read_file"}
    assert api.post("/api/v1/evaluate", json=body, headers=AGENT).status_code == 503


# Email


def test_email_link_needs_a_click_to_decide(api, evaluate, monkeypatch):
    sent = []

    class SMTP:
        def __init__(self, *args, **kwargs): ...
        def __enter__(self):
            return self

        def __exit__(self, *args): ...
        def send_message(self, message):
            sent.append(message.get_content())

    monkeypatch.setattr(mailer.smtplib, "SMTP", SMTP)
    monkeypatch.setenv("APPROVAL_EMAIL_TO", "maya@example.com")
    args = {**CHARGE, "note": "<script>alert(1)</script>", "card": {"api_key": "sk-123"}}
    review_id = evaluate("stripe_charge", args)["review_id"]
    link = next(line for line in sent[0].splitlines() if "/approval/confirm" in line)
    path = link.removeprefix("http://localhost:8000")

    page = api.get(path)
    assert page.status_code == 200 and "<script>" not in page.text and "sk-123" not in page.text
    assert status(api, review_id) == "pending", "opening the link must not approve"
    assert api.post(f"{path}&decision=approved").status_code == 200
    assert status(api, review_id) == "approved"
    assert api.post(f"{path}&decision=denied").status_code == 409


def test_email_tokens(api):
    token = mailer.make_token("r1", "maya")
    assert mailer.verify_token(token) == ("r1", "maya")
    for bad in (
        token[:-1] + ("0" if token[-1] != "0" else "1"),
        "x",
        "",
        mailer.make_token("r1", expires_in=-1),
    ):
        with pytest.raises(ValueError):
            mailer.verify_token(bad)
        assert api.post(f"/approval/confirm?token={bad}&decision=approved").status_code == 400
