"""Optional Open Policy Agent check. Used only when SURAKSHA_OPA_URL is set.

OPA answers /v1/data/suraksha/authz/decision with
{"result": {"decision": "ALLOW" | "BLOCK" | "REVIEW", "reason": "...", "policy_matched": "..."}}
"""

from __future__ import annotations

import logging
import os
from typing import Any

import httpx

from .policies import SEVERITY, Verdict

logger = logging.getLogger("suraksha.opa")

# Slow to build, so do it once and not on every call.
_SSL = httpx.create_ssl_context()


async def evaluate(policy_input: dict[str, Any]) -> Verdict | None:
    """Return OPA's verdict, or None when OPA is not configured. No clear answer means BLOCK."""
    url = os.getenv("SURAKSHA_OPA_URL")
    if not url:
        return None
    try:
        async with httpx.AsyncClient(timeout=float(os.getenv("SURAKSHA_OPA_TIMEOUT_SEC", "2")), verify=_SSL) as client:
            response = await client.post(f"{url}/v1/data/suraksha/authz/decision", json={"input": policy_input})
            response.raise_for_status()
            result = response.json()["result"]
        if result["decision"] not in SEVERITY:
            raise ValueError(f"unknown decision {result['decision']!r}")
        return Verdict(result["decision"], result.get("reason", ""), result.get("policy_matched"))
    except (httpx.HTTPError, KeyError, TypeError, ValueError) as e:
        logger.error("OPA gave no usable answer, blocking: %r", e)
        return Verdict("BLOCK", "The policy engine is unavailable")
