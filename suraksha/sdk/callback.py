"""LangChain BaseCallbackHandler integration for Suraksha."""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any, Dict, List, Optional, Union

from .client import get_client
from .exceptions import PolicyViolationError
from .guard import _poll_for_approval

logger = logging.getLogger("suraksha.callback")

try:
    from langchain_core.callbacks.base import BaseCallbackHandler
    from langchain_core.outputs import LLMResult
    LANGCHAIN_AVAILABLE = True
except ImportError:
    LANGCHAIN_AVAILABLE = False
    # Provide a stub so the module still imports
    class BaseCallbackHandler:  # type: ignore[no-redef]
        pass


class SurakshaCallbackHandler(BaseCallbackHandler):
    """
    LangChain callback handler that intercepts tool calls and evaluates them
    against the Suraksha control plane before execution.

    Usage:
        from suraksha.sdk.callback import SurakshaCallbackHandler

        handler = SurakshaCallbackHandler(agent_id="my-agent")
        llm = ChatOpenAI(callbacks=[handler])
    """

    def __init__(self, agent_id: str, session_id: str | None = None) -> None:
        if not LANGCHAIN_AVAILABLE:
            raise ImportError("langchain-core is required: pip install langchain-core")
        super().__init__()
        self.agent_id = agent_id
        self.session_id = session_id or str(uuid.uuid4())
        self._client = get_client()

    def on_tool_start(
        self,
        serialized: Dict[str, Any],
        input_str: str,
        *,
        run_id: uuid.UUID,
        parent_run_id: Optional[uuid.UUID] = None,
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        inputs: Optional[Dict[str, Any]] = None,
        **kwargs: Any,
    ) -> Any:
        """Called before every LangChain tool execution."""
        tool_name = serialized.get("name", "unknown_tool")
        args = inputs or {"input": input_str}

        # Run the async evaluate in a blocking manner (LangChain callbacks are sync)
        try:
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(
                self._client.evaluate(
                    agent_id=self.agent_id,
                    session_id=self.session_id,
                    tool_name=tool_name,
                    args=args,
                    context={"triggered_by": "langchain-callback"},
                )
            )
        except Exception as exc:
            logger.warning("[Suraksha] Callback evaluate failed (%s), failing open.", exc)
            return

        decision = result.get("decision", "ALLOW").upper()
        risk_score = float(result.get("risk_score", 0.0))
        reason = result.get("reason", "")
        policy_matched = result.get("policy_matched")

        if decision == "BLOCK":
            raise PolicyViolationError(reason=reason, risk_score=risk_score, policy_name=policy_matched)

        elif decision == "REVIEW":
            review_id = result.get("review_id")
            if review_id:
                try:
                    approval = loop.run_until_complete(_poll_for_approval(self._client, review_id))
                    if approval != "approved":
                        raise PolicyViolationError(
                            reason=f"Human review {approval}", risk_score=risk_score, policy_name=policy_matched
                        )
                except Exception as exc:
                    raise PolicyViolationError(
                        reason=str(exc), risk_score=risk_score, policy_name=policy_matched
                    )
