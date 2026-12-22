"""LangChain integration. Needs: pip install suraksha[langchain]

    handler = SurakshaCallbackHandler(agent_id="my-agent")
    agent.invoke(inputs, config={"callbacks": [handler]})

Pass it in the config of the agent or tool. On the chat model alone it never sees tool calls.
"""

from __future__ import annotations

import asyncio
import uuid
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from langchain_core.callbacks import BaseCallbackHandler

from .client import SurakshaClient


class SurakshaCallbackHandler(BaseCallbackHandler):
    # LangChain logs callback errors and carries on unless this is set. Without it a block does nothing.
    raise_error = True
    run_inline = True

    def __init__(self, agent_id: str, session_id: str | None = None, context: dict[str, Any] | None = None):
        self.agent_id = agent_id
        self.session_id = session_id or str(uuid.uuid4())
        self.context = context or {}

    def on_tool_start(
        self,
        serialized: dict[str, Any],
        input_str: str,
        *,
        inputs: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        check = SurakshaClient().authorize(
            agent_id=self.agent_id,
            session_id=self.session_id,
            tool_name=(serialized or {}).get("name") or kwargs.get("name") or "unknown_tool",
            args=inputs if inputs is not None else {"input": input_str},
            context=self.context,
        )
        # This method is sync but may be called inside a running event loop, so use a separate thread.
        with ThreadPoolExecutor(1) as pool:
            pool.submit(asyncio.run, check).result()
