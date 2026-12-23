"""HTTP client for the Suraksha control plane, and the one place that decides if an action may run."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any

import httpx

from .exceptions import ControlPlaneUnavailableError, PolicyViolationError, SurakshaTimeoutError

logger = logging.getLogger("suraksha.sdk")

# Slow to build, so do it once and not on every call.
_SSL = httpx.create_ssl_context()


def _fail_open() -> bool:
    return os.getenv("SURAKSHA_FAIL_OPEN", "false").lower() == "true"


class SurakshaClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None, timeout: float | None = None):
        self.base_url = (base_url or os.getenv("SURAKSHA_API_URL", "http://localhost:8000")).rstrip("/")
        self.headers = {
            "X-API-Key": api_key or os.getenv("SURAKSHA_API_KEY", ""),
            "Content-Type": "application/json",
        }
        self.timeout = timeout or float(os.getenv("SURAKSHA_TIMEOUT_SEC", "5"))

    async def _request(self, method: str, path: str, **kwargs: Any) -> dict[str, Any]:
        async with httpx.AsyncClient(headers=self.headers, timeout=self.timeout, verify=_SSL) as client:
            response = await client.request(method, f"{self.base_url}/api/v1{path}", **kwargs)
            response.raise_for_status()
            return response.json()

    async def evaluate(self, **action: Any) -> dict[str, Any]:
        # default=str: tool arguments can be any Python object
        return await self._request("POST", "/evaluate", content=json.dumps(action, default=str))

    async def get_approval_result(self, review_id: str) -> dict[str, Any]:
        return await self._request("GET", f"/review/{review_id}/result")

    async def authorize(self, **action: Any) -> None:
        """Return only if the action may run. Otherwise raise a SurakshaError."""
        try:
            result = await self.evaluate(**action)
            decision, risk = result["decision"], float(result["risk_score"])
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
            if _fail_open():
                logger.warning("No answer from the control plane (%r). SURAKSHA_FAIL_OPEN is on: running anyway", e)
                return
            raise ControlPlaneUnavailableError(f"[Suraksha] No answer, action not run: {e!r}") from e
        if decision == "ALLOW":
            return
        policy, reason = result.get("policy_matched"), result.get("reason", "")
        if decision != "REVIEW":
            raise PolicyViolationError(reason or f"Unknown decision {decision!r}", risk, policy)
        status = await self._wait_for_review(result["review_id"], result["review_timeout_seconds"])
        if status != "approved":
            raise PolicyViolationError(f"A person {status} it: {reason}", risk, policy)

    async def _wait_for_review(self, review_id: str, timeout: float) -> str:
        deadline = time.monotonic() + timeout
        interval = float(os.getenv("SURAKSHA_REVIEW_POLL_INTERVAL", "3"))
        while True:
            await asyncio.sleep(max(0, min(interval, deadline - time.monotonic())))
            last_try = time.monotonic() >= deadline
            try:
                status = (await self.get_approval_result(review_id))["status"]
            except (httpx.HTTPError, ValueError, KeyError):
                status = "unknown"  # a short outage must not lose the review
            if status in ("approved", "denied"):
                return status
            if last_try or status == "timeout":
                raise SurakshaTimeoutError(timeout)
