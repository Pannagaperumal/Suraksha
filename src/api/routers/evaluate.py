"""
POST /api/v1/evaluate — core decision endpoint.

Flow:
  1. Hash & sanitize args
  2. Score risk
  3. Try OPA; if unreachable, fall back to built-in rule engine
  4. Write audit log row (background task — non-blocking)
  5. Return decision
"""

from __future__ import annotations

import hashlib
import json
import logging
import re
import time
import uuid
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.database import get_db
from ..db.schema import ActionEvent, ReviewRequest
from ..models.action import ActionRequest, EvaluationResponse
from ..services import approval as approval_svc
from ..services import opa as opa_svc
from ..services.risk import score_action
from ..services import mailer as mailer_svc
import os

logger = logging.getLogger("suraksha.evaluate")
router = APIRouter()

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_PII_KEYS = re.compile(
    r"(password|secret|token|ssn|credit_card|card_number|cvv|pin|key)", re.IGNORECASE
)


def _hash_args(args: dict[str, Any]) -> str:
    serialised = json.dumps(args, sort_keys=True, default=str)
    return hashlib.sha256(serialised.encode()).hexdigest()


def _sanitize_args(args: dict[str, Any]) -> dict[str, Any]:
    """Return a PII-stripped copy safe to store in the DB."""
    return {
        k: ("***" if _PII_KEYS.search(k) else v)
        for k, v in args.items()
    }


# ---------------------------------------------------------------------------
# Built-in rule engine (fallback when OPA is not available)
# ---------------------------------------------------------------------------

import yaml
import os

_POLICY_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "policy-engine", "policies", "default.yaml"
)


def _load_policies() -> list[dict]:
    try:
        with open(_POLICY_PATH) as f:
            data = yaml.safe_load(f)
            return data.get("policies", [])
    except Exception:
        return []


def _match_policies(tool_name: str, args: dict[str, Any], risk_score: float) -> dict[str, Any]:
    """Evaluate built-in YAML policies. Returns first matching rule's action."""
    policies = _load_policies()
    for pol in policies:
        for rule in pol.get("rules", []):
            condition = rule.get("if", {})
            # Tool name check
            if condition.get("tool") and condition["tool"] != tool_name:
                continue
            # Args pattern matching
            args_match = condition.get("args_match", {})
            matched = True
            for key, pattern in args_match.items():
                if key.endswith("_gt"):
                    field = key[:-3]
                    try:
                        if float(args.get(field, 0)) <= float(pattern):
                            matched = False
                            break
                    except (ValueError, TypeError):
                        matched = False
                        break
                elif key == "query_pattern":
                    query = args.get("query", "")
                    if not re.search(pattern, str(query), re.IGNORECASE):
                        matched = False
                        break
                else:
                    if str(args.get(key, "")) != str(pattern):
                        matched = False
                        break
            if matched:
                return {
                    "decision": rule.get("action", "BLOCK"),
                    "reason": rule.get("reason", "Policy matched"),
                    "policy_matched": pol.get("name"),
                    "notify_channel": pol.get("notify_channel"),
                }

    # Risk-score-based fallback
    if risk_score >= 0.8:
        return {
            "decision": "BLOCK",
            "reason": f"Risk score {risk_score:.2f} exceeds block threshold",
            "policy_matched": None,
            "notify_channel": None,
        }
    if risk_score >= 0.6:
        return {
            "decision": "REVIEW",
            "reason": f"Risk score {risk_score:.2f} requires human review",
            "policy_matched": None,
            "notify_channel": None,
        }
    return {
        "decision": "ALLOW",
        "reason": "No policy matched",
        "policy_matched": None,
        "notify_channel": None,
    }


# ---------------------------------------------------------------------------
# Background audit writer
# ---------------------------------------------------------------------------

async def _write_audit(
    db: AsyncSession,
    req: ActionRequest,
    decision: str,
    policy_matched: str | None,
    risk_score: float,
    reason: str,
    latency_ms: int,
    review_id: str | None,
) -> None:
    try:
        event = ActionEvent(
            id=uuid.uuid4(),
            agent_id=req.agent_id,
            session_id=req.session_id,
            tool_name=req.tool_name,
            args_hash=_hash_args(req.args),
            args_safe=_sanitize_args(req.args),
            policy_name=policy_matched,
            decision=decision.lower(),
            risk_score=risk_score,
            latency_ms=latency_ms,
            reason=reason,
        )
        db.add(event)

        if decision.upper() == "REVIEW" and review_id:
            review = ReviewRequest(
                id=review_id,
                action_event_id=event.id,
                status="pending",
            )
            db.add(review)

        await db.commit()
    except Exception:
        logger.exception("[Suraksha] Failed to write audit log for agent=%s tool=%s", req.agent_id, req.tool_name)


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate(
    req: ActionRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
) -> EvaluationResponse:
    t0 = time.monotonic()

    # 1. Score risk
    risk_score = score_action(req.tool_name, req.args, req.context)

    # 2. Try OPA
    opa_result = await opa_svc.evaluate_policy(req.tool_name, req.args, req.context, risk_score)
    if opa_result.get("decision"):
        decision = opa_result["decision"].upper()
        reason = opa_result["reason"]
        policy_matched = opa_result.get("policy_matched")
        notify_channel = None
    else:
        # 3. Fallback to built-in rule engine
        fb = _match_policies(req.tool_name, req.args, risk_score)
        decision = fb["decision"].upper()
        reason = fb["reason"]
        policy_matched = fb.get("policy_matched")
        notify_channel = fb.get("notify_channel")

    latency_ms = int((time.monotonic() - t0) * 1000)

    # 4. Handle REVIEW — create approval record and notify Slack
    review_id: str | None = None
    if decision == "REVIEW":
        review_id = approval_svc.create_review(
            action_event_id=str(uuid.uuid4()),
            agent_id=req.agent_id,
            session_id=req.session_id,
            tool_name=req.tool_name,
            args=req.args,
            risk_score=risk_score,
            reason=reason,
            notify_channel=notify_channel,
        )
        background_tasks.add_task(
            approval_svc.post_slack_approval_request,
            review_id=review_id,
            agent_id=req.agent_id,
            session_id=req.session_id,
            tool_name=req.tool_name,
            args=req.args,
            risk_score=risk_score,
            reason=reason,
            channel=notify_channel or "#ai-approvals",
        )
        # Send email approval if configured
        approver_email = os.getenv("APPROVAL_EMAIL_TO")
        if approver_email:
            # Fire-and-forget; mailer handles logging on failure
            background_tasks.add_task(mailer_svc.send_approval_email, review_id, approver_email)

    # 5. Write audit log (background — never blocks response)
    background_tasks.add_task(
        _write_audit,
        db, req, decision, policy_matched, risk_score, reason, latency_ms, review_id,
    )

    return EvaluationResponse(
        decision=decision,
        reason=reason,
        risk_score=risk_score,
        policy_matched=policy_matched,
        review_id=review_id,
        latency_ms=latency_ms,
    )


@router.get("/review/{review_id}/result")
async def get_review_result(review_id: str) -> dict:
    """Poll endpoint for SDK to check human approval status."""
    review = approval_svc.get_review(review_id)
    if not review:
        return {"status": "not_found"}
    return {
        "review_id": review_id,
        "status": review["status"],
        "reviewer_id": review.get("reviewer_id"),
        "decided_at": review.get("decided_at"),
    }


@router.post("/review/{review_id}/approve")
async def manual_approve(review_id: str) -> dict:
    """Manual approval endpoint for testing."""
    success = approval_svc.record_decision(review_id, "approved", reviewer_id="manual_test_user")
    if success:
        review = approval_svc.get_review(review_id)
        return {
            "review_id": review_id,
            "status": "approved",
            "message": "Action approved manually"
        }
    return {"status": "error", "message": "Review not found"}


@router.post("/review/{review_id}/deny")
async def manual_deny(review_id: str) -> dict:
    """Manual deny endpoint for testing."""
    success = approval_svc.record_decision(review_id, "denied", reviewer_id="manual_test_user")
    if success:
        review = approval_svc.get_review(review_id)
        return {
            "review_id": review_id,
            "status": "denied",
            "message": "Action denied manually"
        }
    return {"status": "error", "message": "Review not found"}
