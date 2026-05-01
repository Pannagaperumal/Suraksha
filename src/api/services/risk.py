"""Risk scoring service.

Combines multiple signals into a 0.0–1.0 risk score.

Weights (must sum to 1.0):
  reversibility    35%
  blast_radius     25%
  environment      20%
  tool_category    15%
  time_of_day       5%
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

# ---------------------------------------------------------------------------
# Individual signal scorers
# ---------------------------------------------------------------------------

_DESTRUCTIVE_PATTERNS = re.compile(
    r"\b(DELETE|DROP|TRUNCATE|EXEC|EXECUTE|ALTER|MODIFY|UPDATE)\b", re.IGNORECASE
)
_BULK_PATTERNS = re.compile(
    r"\bWHERE\s+1\s*=\s*1\b|\bWHERE\s+TRUE\b|SELECT\s+\*|LIMIT\s+\d{4,}", re.IGNORECASE
)


def reversibility_score(tool_name: str, args: dict[str, Any]) -> float:
    """High score for irreversible / destructive operations."""
    args_str = " ".join(str(v) for v in args.values())
    full_text = f"{tool_name} {args_str}"

    if _DESTRUCTIVE_PATTERNS.search(full_text):
        return 1.0
    # Write operations that are harder to undo
    if any(kw in tool_name.lower() for kw in ("write", "send", "post", "charge", "delete", "remove")):
        return 0.7
    # Read-only operations
    if any(kw in tool_name.lower() for kw in ("read", "get", "fetch", "list", "select", "search")):
        return 0.1
    return 0.3


def blast_radius_score(args: dict[str, Any]) -> float:
    """High score when many records / recipients are affected."""
    args_str = " ".join(str(v) for v in args.values())

    # Bulk DB op
    if _BULK_PATTERNS.search(args_str):
        return 1.0

    # Explicit count fields
    for key in ("recipient_count", "count", "limit", "batch_size"):
        val = args.get(key)
        if val is not None:
            try:
                n = int(val)
                if n > 1000:
                    return 1.0
                if n > 100:
                    return 0.7
                if n > 10:
                    return 0.4
            except (ValueError, TypeError):
                pass

    # Financial amount
    amount = args.get("amount")
    if amount is not None:
        try:
            a = float(amount)
            if a > 10_000:
                return 1.0
            if a > 1_000:
                return 0.7
            if a > 500:
                return 0.5
        except (ValueError, TypeError):
            pass

    return 0.1


def environment_score(context: dict[str, Any]) -> float:
    """High score for production environments."""
    env = str(context.get("environment", "")).lower()
    if env in ("prod", "production"):
        return 1.0
    if env in ("staging", "stage"):
        return 0.5
    if env in ("dev", "development", "local", "test"):
        return 0.0
    # Unknown environment — treat as medium risk
    return 0.4


def tool_category_score(tool_name: str) -> float:
    """High score for tools with external/destructive effects."""
    name = tool_name.lower()
    if any(kw in name for kw in ("delete", "drop", "truncate", "destroy", "remove")):
        return 1.0
    if any(kw in name for kw in ("charge", "payment", "stripe", "wire", "transfer")):
        return 0.9
    if any(kw in name for kw in ("email", "sms", "notify", "send", "publish")):
        return 0.6
    if any(kw in name for kw in ("write", "update", "insert", "post", "put", "patch")):
        return 0.5
    if any(kw in name for kw in ("read", "get", "fetch", "list", "query", "search")):
        return 0.1
    return 0.3


def time_of_day_score() -> float:
    """Higher score outside business hours (UTC)."""
    now = datetime.now(timezone.utc)
    hour = now.hour
    weekday = now.weekday()  # 0=Mon, 6=Sun

    if weekday >= 5:  # weekend
        return 1.0
    if 9 <= hour < 18:  # business hours
        return 0.0
    return 0.5  # off-hours weekday


# ---------------------------------------------------------------------------
# Composite scorer
# ---------------------------------------------------------------------------


def score_action(tool_name: str, args: dict[str, Any], context: dict[str, Any]) -> float:
    """
    Returns a risk score in [0.0, 1.0].

    Weights:
      reversibility  35%
      blast_radius   25%
      environment    20%
      tool_category  15%
      time_of_day     5%
    """
    score = 0.0
    score += reversibility_score(tool_name, args) * 0.35
    score += blast_radius_score(args) * 0.25
    score += environment_score(context) * 0.20
    score += tool_category_score(tool_name) * 0.15
    score += time_of_day_score() * 0.05
    return min(round(score, 4), 1.0)
