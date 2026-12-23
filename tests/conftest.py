import os
import tempfile

# Set before the app is imported: the database engine is created at import.
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{tempfile.mkdtemp()}/test.db"
os.environ["SURAKSHA_API_KEY"] = "agent-secret"
os.environ["SURAKSHA_APPROVER_KEY"] = "approver-secret"
os.environ["SURAKSHA_REVIEW_POLL_INTERVAL"] = "0.01"

import pytest
from fastapi.testclient import TestClient

from suraksha.api.main import app

AGENT = {"X-API-Key": "agent-secret"}
APPROVER = {"X-API-Key": "approver-secret"}


@pytest.fixture
def api():
    with TestClient(app) as client:
        yield client


@pytest.fixture
def evaluate(api):
    def call(tool="read_file", args=None, **extra):
        body = {"agent_id": "a", "session_id": "s", "tool_name": tool, "args": args or {}, **extra}
        response = api.post("/api/v1/evaluate", json=body, headers=AGENT)
        assert response.status_code == 200, response.text
        return response.json()

    return call


@pytest.fixture
def sdk(api, monkeypatch):
    """Point the SDK at the in-process app."""
    from suraksha.sdk.client import SurakshaClient

    async def request(self, method, path, **kwargs):
        response = api.request(method, f"/api/v1{path}", headers=self.headers, **kwargs)
        response.raise_for_status()
        return response.json()

    monkeypatch.setattr(SurakshaClient, "_request", request)
