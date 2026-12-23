"""Exceptions raised when an action must not run."""


class SurakshaError(Exception):
    """Base class: the action did not run."""


class PolicyViolationError(SurakshaError):
    """The action was blocked, or a person said no."""

    def __init__(self, reason: str, risk_score: float = 0.0, policy_name: str | None = None):
        self.reason = reason
        self.risk_score = risk_score
        self.policy_name = policy_name
        policy = f" by policy '{policy_name}'" if policy_name else ""
        super().__init__(f"[Suraksha] Action blocked{policy}: {reason} (risk={risk_score:.2f})")


class SurakshaTimeoutError(SurakshaError):
    """Nobody answered the review in time."""

    def __init__(self, timeout_seconds: float):
        self.timeout_seconds = timeout_seconds
        super().__init__(f"[Suraksha] No human decision after {timeout_seconds:.0f}s, action not run")


class ControlPlaneUnavailableError(SurakshaError):
    """The control plane gave no usable answer, so the action was not run."""
