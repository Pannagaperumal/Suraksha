import asyncio

import pytest
from conftest import APPROVER
from langchain_core.tools import tool

from suraksha.sdk import (
    ControlPlaneUnavailableError,
    PolicyViolationError,
    SurakshaTimeoutError,
    guard,
    set_agent_context,
)
from suraksha.sdk.callback import SurakshaCallbackHandler
from suraksha.sdk.client import SurakshaClient
from suraksha.slack_bot import bot, messages

ran = []


@pytest.fixture(autouse=True)
def clear():
    ran.clear()


@guard()
async def database_query(query):
    ran.append(query)
    return "rows"


@guard()
async def stripe_charge(amount):
    ran.append(amount)


def answer(monkeypatch, result):
    async def request(self, method, path, **kwargs):
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(SurakshaClient, "_request", request)


def test_guard_allows_and_blocks(sdk):
    set_agent_context("a")
    assert asyncio.run(database_query("SELECT 1")) == "rows"
    with pytest.raises(PolicyViolationError):
        asyncio.run(database_query("DROP TABLE users"))
    assert ran == ["SELECT 1"]


def test_guard_works_on_methods_and_any_argument(sdk):
    class Tools:
        @guard()
        async def read_thing(self, thing):
            return thing

    thing = object()
    assert asyncio.run(Tools().read_thing(thing)) is thing


@pytest.mark.parametrize("result", [{}, {"decision": "ALLOW"}, [], ValueError("not json")])
def test_unusable_answers_block(monkeypatch, result):
    answer(monkeypatch, result)
    with pytest.raises(ControlPlaneUnavailableError):
        asyncio.run(database_query("SELECT 1"))
    assert ran == []


def test_unknown_decision_blocks(monkeypatch):
    answer(monkeypatch, {"decision": "MAYBE", "risk_score": 0})
    with pytest.raises(PolicyViolationError):
        asyncio.run(database_query("SELECT 1"))
    assert ran == []


def test_unreachable_control_plane(monkeypatch):
    monkeypatch.setenv("SURAKSHA_API_URL", "http://localhost:9")
    with pytest.raises(ControlPlaneUnavailableError):
        asyncio.run(database_query("SELECT 1"))
    assert ran == []
    monkeypatch.setenv("SURAKSHA_FAIL_OPEN", "true")
    assert asyncio.run(database_query("SELECT 1")) == "rows"


@pytest.mark.parametrize("decision", ["approved", "denied"])
def test_guard_waits_for_a_person(sdk, api, monkeypatch, decision):
    poll = SurakshaClient.get_approval_result

    async def decide_then_poll(self, review_id):
        body = {"decision": decision, "reviewer_id": "maya"}
        api.post(f"/api/v1/review/{review_id}/decide", json=body, headers=APPROVER)
        return await poll(self, review_id)

    monkeypatch.setattr(SurakshaClient, "get_approval_result", decide_then_poll)
    if decision == "approved":
        asyncio.run(stripe_charge(900))
        assert ran == [900]
    else:
        with pytest.raises(PolicyViolationError):
            asyncio.run(stripe_charge(900))
        assert ran == []


def test_guard_gives_up_when_nobody_answers(monkeypatch):
    answer(
        monkeypatch,
        {
            "decision": "REVIEW",
            "risk_score": 1,
            "review_id": "r",
            "review_timeout_seconds": 0.05,
            "status": "pending",
        },
    )
    with pytest.raises(SurakshaTimeoutError):
        asyncio.run(stripe_charge(900))
    assert ran == []


@tool("database_query")
def lc_query(query: str) -> str:
    """Run a query."""
    ran.append(query)
    return "rows"


def test_langchain_tool_is_really_stopped(sdk):
    config = {"callbacks": [SurakshaCallbackHandler("a")]}
    assert lc_query.invoke({"query": "SELECT 1"}, config=config) == "rows"
    with pytest.raises(PolicyViolationError):
        lc_query.invoke({"query": "DROP TABLE users"}, config=config)
    with pytest.raises(PolicyViolationError):
        asyncio.run(lc_query.ainvoke({"query": "DROP TABLE users"}, config=config))
    assert ran == ["SELECT 1"]


def test_langchain_plain_text_input_is_checked(sdk):
    with pytest.raises(PolicyViolationError):
        lc_query.invoke("DROP TABLE users", config={"callbacks": [SurakshaCallbackHandler("a")]})
    assert ran == []


def test_waiting_does_not_freeze_other_work(monkeypatch):
    async def slow(self, **action):
        await asyncio.sleep(0.3)

    monkeypatch.setattr(SurakshaClient, "authorize", slow)

    @tool
    async def async_tool(x: str) -> str:
        """Do nothing."""
        return x

    async def main():
        call = asyncio.create_task(async_tool.ainvoke({"x": "1"}, config={"callbacks": [SurakshaCallbackHandler("a")]}))
        ticks = 0
        while not call.done():
            await asyncio.sleep(0.01)
            ticks += 1
        return ticks

    assert asyncio.run(main()) > 5


def test_approval_in_the_last_moment_counts(monkeypatch):
    monkeypatch.setenv("SURAKSHA_REVIEW_POLL_INTERVAL", "60")
    answer(
        monkeypatch,
        {"decision": "REVIEW", "risk_score": 1, "review_id": "r", "review_timeout_seconds": 0.05, "status": "approved"},
    )
    asyncio.run(stripe_charge(900))
    assert ran == [900]


def test_slack_buttons(api, evaluate, monkeypatch):
    from types import SimpleNamespace

    from suraksha.api.db.schema import now

    review_id = evaluate("stripe_charge", {"amount": 900})["review_id"]
    event = SimpleNamespace(
        agent_id="`<!channel>`", tool_name="t", risk_score=0.5, reason="r", args_safe={"a": "<p>" * 3000}
    )
    blocks = messages.build_request_blocks(SimpleNamespace(id=review_id, expires_at=now()), event)
    assert "<!channel>" not in str(blocks) and "cut:" in str(blocks)
    assert all(len(b["text"]["text"]) <= 3000 for b in blocks if b["type"] == "section")

    monkeypatch.setattr(
        bot.httpx,
        "post",
        lambda url, timeout, **kw: api.post(url.removeprefix("http://localhost:8000"), **kw),
    )
    updates = []
    client = SimpleNamespace(chat_update=lambda **kw: updates.append(kw["text"]))
    body = {
        "actions": [{"value": review_id}],
        "user": {"username": "maya"},
        "container": {"channel_id": "c", "message_ts": "1"},
        "message": {"blocks": blocks},
    }
    bot.handle("approved", body, client)
    bot.handle("denied", body, client)
    assert updates == ["Approved by maya", ":warning: Not recorded: already decided or expired"]
