"""Unit tests for API endpoints."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    """Test the health endpoint."""
    response = await client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "suraksha-control-plane"}


@pytest.mark.asyncio
async def test_evaluate_endpoint_success(
    client: AsyncClient, 
    api_key_headers: dict,
    sample_evaluation_request: dict
) -> None:
    """Test the evaluate endpoint with a valid request."""
    response = await client.post(
        "/api/v1/evaluate",
        json=sample_evaluation_request,
        headers=api_key_headers
    )
    assert response.status_code == 200
    data = response.json()
    assert "decision" in data
    assert "risk_score" in data
    assert "reason" in data


@pytest.mark.asyncio
async def test_evaluate_endpoint_unauthorized(
    client: AsyncClient,
    sample_evaluation_request: dict
) -> None:
    """Test the evaluate endpoint without API key."""
    response = await client.post("/api/v1/evaluate", json=sample_evaluation_request)
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_evaluate_endpoint_invalid_request(
    client: AsyncClient,
    api_key_headers: dict
) -> None:
    """Test the evaluate endpoint with invalid request."""
    response = await client.post(
        "/api/v1/evaluate",
        json={"invalid": "data"},
        headers=api_key_headers
    )
    assert response.status_code == 422
