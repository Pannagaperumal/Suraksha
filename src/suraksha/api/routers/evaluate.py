"""POST /api/v1/evaluate: the core decision.

The strictest of the YAML policies, the optional OPA policies and the risk score wins.
The decision is stored before it is returned, so no action runs without a record.
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.schema import ActionEvent, ReviewRequest, now
from ..models.action import ActionRequest, EvaluationResponse
from ..services import approval, mailer, opa, policies
from ..services.policies import PolicyError, Verdict, strictest
from ..services.risk import score_action

logger = logging.getLogger("suraksha.evaluate")
router = APIRouter()

BLOCK_RISK = 0.8
REVIEW_RISK = 0.6

# Short words must be a whole part of the name: "pin" must not hide "shipping_address" from the reviewer.
_SECRET_NAMES = re.compile(
    r"passw|secret|credential|authorization|cookie|api_?key|auth_?token|credit_?card|card_?number"
    r"|(^|_)(pin|key|token|ssn|cvv)(_|$)"
)


def _is_secret(name: str) -> bool:
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|[^A-Za-z0-9]+", "_", name)  # apiKey and api-key become api_key
    return bool(_SECRET_NAMES.search(words.lower()))


def _hide_secrets(value: Any) -> Any:
    if isinstance(value, dict):
        return {k: "***" if _is_secret(str(k)) else _hide_secrets(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_hide_secrets(v) for v in value]
    return value


def _risk_verdict(risk: float) -> Verdict:
    if risk >= BLOCK_RISK:
        return Verdict("BLOCK", f"Risk score {risk:.2f} is above the block limit")
    if risk >= REVIEW_RISK:
        return Verdict("REVIEW", f"Risk score {risk:.2f} needs a human review")
    return Verdict("ALLOW", "No policy matched")


async def decide(req: ActionRequest, risk: float) -> Verdict:
    try:
        # An explicit ALLOW rule replaces the risk score. OPA can still be stricter.
        verdict = policies.match(req.tool_name, req.args) or _risk_verdict(risk)
    except PolicyError as e:
        logger.error("Policies can't be loaded, blocking: %s", e)
        return Verdict("BLOCK", "The policies could not be loaded")
    opa_verdict = await opa.evaluate({**req.model_dump(), "risk_score": risk})
    if opa_verdict:
        verdict = strictest([verdict, opa_verdict])
    limit = req.require_approval_above_risk
    if verdict.decision == "ALLOW" and limit is not None and risk > limit:
        verdict = Verdict("REVIEW", f"Risk score {risk:.2f} is above this tool's limit of {limit:.2f}")
    return verdict


@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate(
    req: ActionRequest, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db)
) -> EvaluationResponse:
    start = time.perf_counter()
    risk = score_action(req.tool_name, req.args, req.context)
    verdict = await decide(req, risk)
    latency_ms = round((time.perf_counter() - start) * 1000)

    event = ActionEvent(
        agent_id=req.agent_id,
        session_id=req.session_id,
        tool_name=req.tool_name,
        args_hash=hashlib.sha256(json.dumps(req.args, sort_keys=True).encode()).hexdigest(),
        args_safe=_hide_secrets(req.args),
        policy_name=verdict.policy_matched,
        decision=verdict.decision.lower(),
        risk_score=risk,
        latency_ms=latency_ms,
        reason=verdict.reason,
    )
    review = None
    try:
        db.add(event)
        await db.flush()
        if verdict.decision == "REVIEW":
            review = ReviewRequest(
                action_event_id=event.id, expires_at=now() + timedelta(seconds=verdict.timeout_seconds)
            )
            db.add(review)
        await db.commit()
    except (SQLAlchemyError, OSError) as e:
        logger.exception("Could not record the decision")
        raise HTTPException(status_code=503, detail="The decision could not be recorded") from e

    if review:
        background_tasks.add_task(approval.post_slack_request, review, event, verdict.notify_channel)
        background_tasks.add_task(
            mailer.send_approval_email, review.id, req.tool_name, verdict.reason, verdict.timeout_seconds
        )
    return EvaluationResponse(
        decision=verdict.decision,
        reason=verdict.reason,
        risk_score=risk,
        policy_matched=verdict.policy_matched,
        review_id=review.id if review else None,
        review_timeout_seconds=verdict.timeout_seconds if review else None,
        latency_ms=latency_ms,
    )
