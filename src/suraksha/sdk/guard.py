"""The @guard decorator: check an async tool function before every call.

from suraksha.sdk import guard, set_agent_context

set_agent_context("billing-agent")

@guard(require_approval_above_risk=0.5)
async def delete_records(table: str, where: str): ...
"""

from __future__ import annotations

import contextvars
import functools
import inspect
import uuid
from collections.abc import Callable
from typing import Any

from .client import SurakshaClient

_agent_id: contextvars.ContextVar[str] = contextvars.ContextVar("agent_id", default="unknown")
_session_id: contextvars.ContextVar[str] = contextvars.ContextVar("session_id", default="")


def set_agent_context(agent_id: str, session_id: str | None = None) -> None:
    """Call this at the start of an agent run, so every guarded call carries its identity."""
    _agent_id.set(agent_id)
    _session_id.set(session_id or str(uuid.uuid4()))


def guard(
    require_approval_above_risk: float | None = None, context: dict[str, Any] | None = None
) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """The function's name is the tool name that policies match on."""

    def decorator(fn: Callable[..., Any]) -> Callable[..., Any]:
        if not inspect.iscoroutinefunction(fn):
            raise TypeError(f"@guard needs an async function, {fn.__name__} is not")
        signature = inspect.signature(fn)

        @functools.wraps(fn)
        async def wrapper(*args: Any, **kwargs: Any) -> Any:
            bound = signature.bind(*args, **kwargs)
            bound.apply_defaults()
            tool_args = {k: v for k, v in bound.arguments.items() if k not in ("self", "cls")}
            await SurakshaClient().authorize(
                agent_id=_agent_id.get(),
                session_id=_session_id.get(),
                tool_name=fn.__name__,
                args=tool_args,
                context=context or {},
                require_approval_above_risk=require_approval_above_risk,
            )
            return await fn(*args, **kwargs)

        return wrapper

    return decorator
