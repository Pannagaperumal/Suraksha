"""Pytest configuration and fixtures."""

import pytest
import asyncio
from typing import AsyncGenerator
from httpx import AsyncClient

from src.suraksha.api.main import app


@pytest.fixture(scope="session")
def event_loop() -> asyncio.AbstractEventLoop:
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    """Create a test client for the FastAPI app."""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


@pytest.fixture
def api_key_headers() -> dict:
    """Return headers with API key for testing."""
    return {"X-API-Key": "dev-key"}


@pytest.fixture
def sample_evaluation_request() -> dict:
    """Sample evaluation request for testing."""
    return {
        "agent_id": "test-agent-123",
        "session_id": "test-session-456",
        "tool_name": "database_query",
        "args": {"query": "SELECT * FROM users", "database": "production"},
        "context": {"environment": "production", "user_id": "user-789"}
    }


@pytest.fixture
def sample_policy() -> dict:
    """Sample policy for testing."""
    return {
        "name": "test_policy",
        "description": "Test policy for unit tests",
        "rules": [
            {
                "if": {
                    "tool": "database_query",
                    "args_match": {"query_pattern": "^(DELETE|DROP|TRUNCATE)"}
                },
                "action": "BLOCK",
                "reason": "Destructive operations not allowed"
            }
        ]
    }
