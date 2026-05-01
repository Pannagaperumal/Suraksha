"""
@guard decorator — the core interception primitive.

Usage:
    from src.suraksha.sdk.guard import guard

    @guard(policy="no_destructive_db_ops", require_approval_above_risk=0.7)
    async def delete_records(table: str, where: str):
        ...
"""

from __future__ import annotations

import asyncio
import contextvars
import functools
import logging
import os
import uuid
from typing import Any, Callable, TypeVar

import httpx

from .client import get_client
from .exceptions import PolicyViolationError, SurakshaTimeoutError

logger = logging.getLogger("suraksha.guard")

# Context vars so middleware can inject agent/session IDs without thread-local pollution
_agent_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("agent_id", default="unknown")
_session_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("session_id")

FAIL_OPEN: bool = os.getenv("SURAKSHA_FAIL_OPEN", "true").lower() == "true"
REVIEW_POLL_INTERVAL: float = float(os.getenv("SURAKSHA_REVIEW_POLL_INTERVAL", "3"))
REVIEW_MAX_WAIT: float = float(os.getenv("SURAKSHA_REVIEW_MAX_WAIT", "300"))

F = TypeVar("F", bound=Callable[..., Any])


def set_agent_context(agent_id: str, session_id: str | None = None) -> None:
    """Call this at the start of an agent run to inject identity into every @guard call."""
    _agent_id_ctx.set(agent_id)
    _session_id_ctx.set(session_id or str(uuid.uuid4()))


def guard(
    policy: str | None = None,
    require_approval_above_risk: float = 1.1,  # default: never auto-review
    rate_limit: str | None = None,
    extra_context: dict[str, Any] | None = None,
) -> Callable[[F], F]:
    """
    Decorator factory.  Wraps an async tool function so every call is evaluated
    by the Suraksha control plane before execution.
    """

    def decorator(fn: F) -> F:
        tool_name = fn.__name__

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            agent_id = _agent_id_ctx.get()
            session_id = _session_id_ctx.get(str(uuid.uuid4()))

            # Build args dict from positional + keyword args
            import inspect

            sig = inspect.signature(fn)
            bound = sig.bind(*args, **kwargs)
            bound.apply_defaults()
            args_dict = dict(bound.arguments)

            ctx = {**(extra_context or {}), "rate_limit": rate_limit}

            client = get_client()
            try:
                result = await client.evaluate(
                    agent_id=agent_id,
                    session_id=session_id,
                    tool_name=tool_name,
                    args=args_dict,
                    context=ctx,
                )
            except (httpx.HTTPError, httpx.TimeoutException) as exc:
                if FAIL_OPEN:
                    logger.warning(
                        "[Suraksha] Control plane unreachable (%s). Failing open for tool '%s'.",
                        exc,
                        tool_name,
                    )
                    return await fn(*args, **kwargs)
                raise

            decision = result.get("decision", "ALLOW").upper()
            risk_score = float(result.get("risk_score", 0.0))
            reason = result.get("reason", "")
            policy_matched = result.get("policy_matched")

            if decision == "ALLOW":
                return await fn(*args, **kwargs)

            elif decision == "BLOCK":
                raise PolicyViolationError(
                    reason=reason,
                    risk_score=risk_score,
                    policy_name=policy_matched,
                )

            elif decision == "REVIEW":
                review_id = result.get("review_id")
                if not review_id:
                    raise PolicyViolationError(
                        reason="REVIEW decision missing review_id",
                        risk_score=risk_score,
                        policy_name=policy_matched,
                    )

                approval = await _poll_for_approval(client, review_id)

                if approval == "approved":
                    logger.info("[Suraksha] Human approved action '%s' (review=%s)", tool_name, review_id)
                    return await fn(*args, **kwargs)
                else:
                    raise PolicyViolationError(
                        reason=f"Human review {approval} — action aborted",
                        risk_score=risk_score,
                        policy_name=policy_matched,
                    )

            else:
                # Unknown decision — fail open with warning
                logger.warning("[Suraksha] Unknown decision '%s', failing open.", decision)
                return await fn(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator


async def _poll_for_approval(client: Any, review_id: str) -> str:
    """Poll until the human approves/denies, or timeout elapses."""
    elapsed = 0.0
    while elapsed < REVIEW_MAX_WAIT:
        await asyncio.sleep(REVIEW_POLL_INTERVAL)
        elapsed += REVIEW_POLL_INTERVAL
        try:
            res = await client.get_approval_result(review_id)
        except httpx.HTTPError:
            continue

        status = res.get("status", "pending")
        if status in ("approved", "denied"):
            return status

    raise SurakshaTimeoutError(timeout_seconds=int(REVIEW_MAX_WAIT))
