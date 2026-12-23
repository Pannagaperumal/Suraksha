"""The two API keys: agents ask with one, people approve with the other."""

from __future__ import annotations

import os

DEV_KEYS = {"dev-key", "dev-approver-key"}


def is_development() -> bool:
    return os.getenv("SURAKSHA_ENV") == "development"


def agent_key() -> str:
    return os.getenv("SURAKSHA_API_KEY") or ("dev-key" if is_development() else "")


def approver_key() -> str:
    return os.getenv("SURAKSHA_APPROVER_KEY") or ("dev-approver-key" if is_development() else "")


def check_keys() -> None:
    """Refuse to start with keys that would let an agent approve itself or anyone in."""
    keys = {agent_key(), approver_key()}
    if "" in keys or (keys & DEV_KEYS and not is_development()):
        raise RuntimeError("Set SURAKSHA_API_KEY and SURAKSHA_APPROVER_KEY to your own secret values")
    if len(keys) == 1:
        raise RuntimeError("SURAKSHA_API_KEY and SURAKSHA_APPROVER_KEY must be different")
