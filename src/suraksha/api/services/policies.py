"""YAML policies: load, validate and match.

A policy file that is missing or wrong is an error, never an empty rule set.
"""

from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger("suraksha.policies")

DEFAULT_DIR = Path(__file__).parents[2] / "policies"
SEVERITY = {"ALLOW": 0, "REVIEW": 1, "BLOCK": 2}


class PolicyError(Exception):
    """A policy file is missing or invalid."""


@dataclass
class Verdict:
    decision: str
    reason: str
    policy_matched: str | None = None
    notify_channel: str | None = None
    timeout_seconds: int = 300


def strictest(verdicts: list[Verdict]) -> Verdict:
    return max(verdicts, key=lambda v: SEVERITY[v.decision])


def policies_dirs() -> list[Path]:
    """The built-in policies always apply. POLICIES_DIR adds to them."""
    extra = os.getenv("POLICIES_DIR")
    return [DEFAULT_DIR, Path(extra)] if extra else [DEFAULT_DIR]


def _check_rule(rule: Any) -> None:
    if not isinstance(rule, dict) or not isinstance(rule.get("if"), dict):
        raise PolicyError("each rule needs an 'if' section")
    if rule.get("action") not in SEVERITY:
        raise PolicyError(f"action must be one of {', '.join(SEVERITY)}")
    condition = rule["if"]
    unknown = set(condition) - {"tool", "args_match"}
    if unknown or not condition:
        raise PolicyError(f"'if' takes 'tool' and 'args_match', got: {sorted(unknown) or 'nothing'}")
    if condition.get("tool") == "*":
        raise PolicyError("leave 'tool' out to match every tool")
    if not isinstance(condition.get("args_match", {}), dict):
        raise PolicyError("'args_match' must be a mapping")
    for key, expected in condition.get("args_match", {}).items():
        try:
            if key.endswith("_pattern"):
                re.compile(expected)
            elif key.endswith("_gt"):
                float(expected)
        except (re.error, TypeError, ValueError) as e:
            raise PolicyError(f"bad value for {key}: {e}") from e
    int(rule.get("timeout_seconds", 300))


def _read(directory: Path) -> list[dict[str, Any]]:
    policies: list[dict[str, Any]] = []
    for path in sorted(directory.glob("*.yaml")):
        try:
            loaded = yaml.safe_load(path.read_text(encoding="utf-8"))["policies"]
            for policy in loaded:
                if not policy["name"] or not policy["rules"]:
                    raise PolicyError("each policy needs a name and rules")
                for rule in policy["rules"]:
                    _check_rule(rule)
            policies.extend(loaded)
        except (PolicyError, yaml.YAMLError, OSError, KeyError, TypeError, ValueError) as e:
            raise PolicyError(f"{path.name}: {e}") from e
    if not policies:
        raise PolicyError(f"no policies found in {directory}")
    return policies


_cache: tuple[Any, list[dict[str, Any]]] = (None, [])


def load_policies() -> list[dict[str, Any]]:
    """Return the current policies, reading the files again when they change."""
    global _cache
    directories = policies_dirs()
    files = [p for directory in directories for p in sorted(directory.glob("*.yaml"))]
    signature = directories, [(p, p.stat().st_mtime_ns, p.stat().st_size) for p in files]
    if signature != _cache[0]:
        _cache = (signature, [policy for directory in directories for policy in _read(directory)])
        logger.info("Loaded %d policies from %s", len(_cache[1]), ", ".join(map(str, directories)))
    return _cache[1]


def _matches(rule: dict[str, Any], tool_name: str, args: dict[str, Any]) -> bool:
    condition = rule["if"]
    if condition.get("tool", tool_name) != tool_name:
        return False
    # A rule that restricts this tool also applies when it can't see the field it checks. Otherwise an
    # agent could avoid the rule by passing the argument under another name or as plain text.
    missing_counts = "tool" in condition and rule["action"] != "ALLOW"
    for key, expected in condition.get("args_match", {}).items():
        value = args.get(key.removesuffix("_pattern").removesuffix("_gt"))
        if value is None:
            if missing_counts:
                continue
            return False
        if key.endswith("_pattern"):
            if not re.search(expected, str(value), re.IGNORECASE):
                return False
        elif key.endswith("_gt"):
            try:
                if float(value) <= float(expected):
                    return False
            except (TypeError, ValueError):
                pass  # a limit that can't be checked ("1,000,000") counts as exceeded
        elif str(value) != str(expected):
            return False
    return True


def match(tool_name: str, args: dict[str, Any]) -> Verdict | None:
    """Return the strictest matching rule, or None when no rule matches."""
    found = [
        Verdict(
            decision=rule["action"],
            reason=rule.get("reason", "Policy matched"),
            policy_matched=policy["name"],
            notify_channel=rule.get("notify_channel"),
            timeout_seconds=int(rule.get("timeout_seconds", 300)),
        )
        for policy in load_policies()
        for rule in policy["rules"]
        if _matches(rule, tool_name, args)
    ]
    return strictest(found) if found else None
