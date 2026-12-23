"""GET /api/v1/policies: read-only view. Policies are files, so an agent can't change its own rules."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..services.policies import load_policies

router = APIRouter()


@router.get("/policies")
async def list_policies() -> dict:
    policies = load_policies()
    return {"policies": policies, "count": len(policies)}


@router.get("/policies/{name}")
async def get_policy(name: str) -> dict:
    for policy in load_policies():
        if policy["name"] == name:
            return policy
    raise HTTPException(status_code=404, detail=f"Policy '{name}' not found")
