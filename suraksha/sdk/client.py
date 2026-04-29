"""HTTP client that talks to the Suraksha control plane."""

from __future__ import annotations

import httpx
import logging
import os
from typing import Any

logger = logging.getLogger(__name__)

CONTROL_PLANE_URL = os.getenv("SURAKSHA_API_URL", "http://localhost:8000")
API_KEY = os.getenv("SURAKSHA_API_KEY", "dev-key")
REQUEST_TIMEOUT = float(os.getenv("SURAKSHA_TIMEOUT_SEC", "5"))


class SurakshaClient:
    """Async HTTP client for the /api/v1/evaluate control-plane endpoint."""

    def __init__(
        self,
        base_url: str = CONTROL_PLANE_URL,
        api_key: str = API_KEY,
        timeout: float = REQUEST_TIMEOUT,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {"X-API-Key": api_key, "Content-Type": "application/json"}
        self.timeout = timeout

    async def evaluate(
        self,
        agent_id: str,
        session_id: str,
        tool_name: str,
        args: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        POST /api/v1/evaluate and return the parsed JSON response.

        Returns dict with keys: decision, reason, risk_score, policy_matched, latency_ms
        Raises httpx.HTTPError on transport failures (caller handles fail-open).
        """
        payload = {
            "agent_id": agent_id,
            "session_id": session_id,
            "tool_name": tool_name,
            "args": args,
            "context": context or {},
        }
        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/v1/evaluate", json=payload)
            resp.raise_for_status()
            return resp.json()

    async def get_approval_result(self, review_id: str) -> dict[str, Any]:
        """Poll GET /api/v1/review/{review_id}/result for the human decision."""
        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout) as client:
            resp = await client.get(f"{self.base_url}/api/v1/review/{review_id}/result")
            resp.raise_for_status()
            return resp.json()


# Module-level default client instance
_default_client: SurakshaClient | None = None


def get_client() -> SurakshaClient:
    global _default_client
    if _default_client is None:
        _default_client = SurakshaClient()
    return _default_client
