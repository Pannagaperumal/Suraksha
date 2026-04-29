"""Custom exceptions for the Suraksha SDK."""


class PolicyViolationError(Exception):
    """Raised when an agent action is blocked by a policy."""

    def __init__(self, reason: str, risk_score: float, policy_name: str | None = None):
        self.reason = reason
        self.risk_score = risk_score
        self.policy_name = policy_name
        super().__init__(
            f"[Suraksha] Action blocked by policy '{policy_name}': {reason} "
            f"(risk={risk_score:.2f})"
        )


class SurakshaTimeoutError(Exception):
    """Raised when a REVIEW decision times out waiting for human approval."""

    def __init__(self, timeout_seconds: int = 300):
        self.timeout_seconds = timeout_seconds
        super().__init__(
            f"[Suraksha] Human approval timed out after {timeout_seconds}s — action aborted."
        )


class ControlPlaneUnavailableError(Exception):
    """Raised when the control plane is unreachable (used internally for fail-open logic)."""
    pass
