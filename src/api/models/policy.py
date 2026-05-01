"""Pydantic models for policy objects."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class PolicyRule(BaseModel):
    tool: str | None = None
    args_match: dict[str, Any] = Field(default_factory=dict)


class Policy(BaseModel):
    name: str
    description: str = ""
    action: Literal["ALLOW", "BLOCK", "REVIEW"] = "BLOCK"
    rules: list[PolicyRule] = Field(default_factory=list)
    notify_channel: str | None = None
    timeout_seconds: int = 300
    reason: str = ""
