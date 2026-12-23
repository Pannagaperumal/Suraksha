"""End-to-end check and demo: real API, PostgreSQL and OPA in Docker, driven through the SDK.

uv run python scripts/e2e.py            # needs Docker
"""

import asyncio
import os
import secrets
import subprocess
import time

import httpx

PORT = "18900"
URL = f"http://localhost:{PORT}"
os.environ.update(
    SURAKSHA_PORT=PORT,
    SURAKSHA_API_URL=URL,
    SURAKSHA_API_KEY=secrets.token_hex(16),
    SURAKSHA_APPROVER_KEY=secrets.token_hex(16),
    POSTGRES_PASSWORD=secrets.token_hex(16),
    SURAKSHA_REVIEW_POLL_INTERVAL="0.2",
)

from suraksha.sdk import ControlPlaneUnavailableError, PolicyViolationError, guard, set_agent_context  # noqa: E402

ran = []


@guard()
async def database_query(query):
    ran.append(query)


@guard(context={"environment": "production"})
async def stripe_charge(amount):
    ran.append(amount)


def compose(*args):
    subprocess.run(["docker", "compose", "-p", "suraksha-e2e", *args], check=True, capture_output=True)


def wait_until_healthy():
    for _ in range(60):
        try:
            if httpx.get(f"{URL}/health").is_success:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise SystemExit("the API did not start")


def events():
    response = httpx.get(f"{URL}/api/v1/audit", headers={"X-API-Key": os.environ["SURAKSHA_APPROVER_KEY"]})
    return response.raise_for_status().json()["events"]


async def expect(error, call, message):
    before = len(ran)
    try:
        await call
    except error as e:
        assert len(ran) == before, "the tool ran"
        print(f"ok  {message}\n      {e}")
        return
    raise AssertionError(f"not stopped: {message}")


async def person_decides(decision, restart=False):
    """Wait for the pending review, then answer it with the approver key."""
    for _ in range(50):
        await asyncio.sleep(0.1)
        waiting = [e for e in events() if e["reviewer_action"] == "pending"]
        if waiting:
            break
    if restart:
        await asyncio.to_thread(compose, "restart", "api")
        await asyncio.to_thread(wait_until_healthy)
    body = {"decision": decision, "reviewer_id": "maya"}
    url = f"{URL}/api/v1/review/{waiting[0]['review_id']}/decide"
    response = httpx.post(url, json=body, headers={"X-API-Key": os.environ["SURAKSHA_APPROVER_KEY"]})
    response.raise_for_status()


async def checks():
    set_agent_context("billing-agent")
    await database_query("SELECT name FROM customers")
    assert ran == ["SELECT name FROM customers"]
    print("ok  safe query runs")
    await expect(PolicyViolationError, database_query("DELETE FROM customers"), "destructive query is blocked")

    await asyncio.gather(stripe_charge(900), person_decides("approved", restart=True))
    assert ran[-1] == 900
    print("ok  large payment runs after a person approves, even across an API restart")
    denied = expect(PolicyViolationError, stripe_charge(901), "large payment is stopped when a person says no")
    await asyncio.gather(denied, person_decides("denied"))

    set_agent_context("chat-agent")
    await expect(PolicyViolationError, stripe_charge(20), "Rego rule: only billing agents may charge")
    set_agent_context("billing-agent")

    compose("stop", "opa")
    await expect(PolicyViolationError, database_query("SELECT 1"), "OPA is down: blocked")
    compose("start", "opa")

    compose("stop", "postgres")
    await expect(ControlPlaneUnavailableError, database_query("SELECT 1"), "database is down: blocked")

    compose("stop", "api")
    await expect(ControlPlaneUnavailableError, database_query("SELECT 1"), "Suraksha is down: blocked")


if __name__ == "__main__":
    try:
        compose("up", "-d", "--build", "--wait")
        asyncio.run(checks())
        print("End-to-end check passed")
    except subprocess.CalledProcessError as e:
        raise SystemExit(e.stderr.decode()[-3000:]) from e
    finally:
        compose("down", "-v")
