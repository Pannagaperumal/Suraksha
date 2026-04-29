"""GET/POST /api/v1/policies — simple in-memory policy CRUD (POC)."""

from __future__ import annotations

import yaml
import os
from typing import Any

from fastapi import APIRouter, HTTPException

from ..models.policy import Policy

router = APIRouter()

_POLICY_FILE = os.path.join(
    os.path.dirname(__file__), "..", "..", "policy-engine", "policies", "default.yaml"
)


def _load() -> list[dict]:
    try:
        with open(_POLICY_FILE) as f:
            return yaml.safe_load(f).get("policies", [])
    except Exception:
        return []


def _save(policies: list[dict]) -> None:
    with open(_POLICY_FILE, "w") as f:
        yaml.dump({"policies": policies}, f, default_flow_style=False)


@router.get("/policies")
async def list_policies() -> dict:
    return {"policies": _load()}


@router.get("/policies/{name}")
async def get_policy(name: str) -> dict:
    for p in _load():
        if p.get("name") == name:
            return p
    raise HTTPException(status_code=404, detail=f"Policy '{name}' not found")


@router.post("/policies", status_code=201)
async def create_policy(policy: Policy) -> dict:
    policies = _load()
    if any(p.get("name") == policy.name for p in policies):
        raise HTTPException(status_code=409, detail=f"Policy '{policy.name}' already exists")
    policies.append(policy.model_dump())
    _save(policies)
    return {"status": "created", "name": policy.name}


@router.delete("/policies/{name}", status_code=204)
async def delete_policy(name: str) -> None:
    policies = _load()
    new_policies = [p for p in policies if p.get("name") != name]
    if len(new_policies) == len(policies):
        raise HTTPException(status_code=404, detail=f"Policy '{name}' not found")
    _save(new_policies)
