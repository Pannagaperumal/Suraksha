"""OPA (Open Policy Agent) HTTP client.

OPA runs as a sidecar at http://opa:8181 (or SURAKSHA_OPA_URL).
We call the /v1/data/suraksha/authz/decision endpoint which returns
a structured JSON result.

Response from OPA:
{
  "result": {
    "decision": "ALLOW" | "BLOCK" | "REVIEW",
    "reason": "...",
    "policy_matched": "..."
  }
}
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

logger = logging.getLogger("suraksha.opa")

OPA_URL = os.getenv("SURAKSHA_OPA_URL", "http://localhost:8181")
OPA_TIMEOUT = float(os.getenv("SURAKSHA_OPA_TIMEOUT_SEC", "2"))


async def evaluate_policy(
    tool_name: str,
    args: dict[str, Any],
    context: dict[str, Any],
    risk_score: float,
) -> dict[str, Any]:
    """
    Call OPA and return a dict with keys: decision, reason, policy_matched.
    Falls back to ALLOW if OPA is unreachable (callers may override this).
    """
    input_doc = {
        "input": {
            "tool_name": tool_name,
            "args": args,
            "context": context,
            "risk_score": risk_score,
        }
    }
    try:
        async with httpx.AsyncClient(timeout=OPA_TIMEOUT) as client:
            resp = await client.post(
                f"{OPA_URL}/v1/data/suraksha/authz/decision",
                json=input_doc,
            )
            resp.raise_for_status()
            data = resp.json()
            result = data.get("result", {})
            return {
                "decision": result.get("decision", "ALLOW"),
                "reason": result.get("reason", ""),
                "policy_matched": result.get("policy_matched"),
            }
    except (httpx.HTTPError, httpx.TimeoutException) as exc:
        logger.warning("[Suraksha] OPA unreachable (%s), falling back to rule-based evaluation.", exc)
        return {"decision": None, "reason": "", "policy_matched": None}
