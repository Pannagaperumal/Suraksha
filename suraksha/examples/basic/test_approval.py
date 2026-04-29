# examples/test_approval.py
"""Test script to demonstrate approval flow with manual approval."""

import os
import asyncio
import time
import requests
from suraksha.sdk.guard import guard
from suraksha.sdk.exceptions import PolicyViolationError, SurakshaTimeoutError

# Ensure the API URL and key are set for the guard's client
os.environ.setdefault("SURAKSHA_API_URL", "http://localhost:8000")
os.environ.setdefault("SURAKSHA_API_KEY", "dev-key")

API_BASE = "http://localhost:8000/api/v1"
API_KEY = "dev-key"
HEADERS = {"X-API-Key": API_KEY}

@guard(
    policy="financial_threshold",
    require_approval_above_risk=0.5,
    rate_limit="100/hour",
)
async def stripe_charge(amount: int, customer_id: str):
    """Simulated Stripe payment charge."""
    print(f"[FAKE STRIPE] Charging ${amount/100:.2f} to customer {customer_id}")
    return f"Charged ${amount/100:.2f} successfully"

@guard(
    policy="mass_communication",
    require_approval_above_risk=0.3,
    rate_limit="10/hour",
)
async def send_email(subject: str, body: str, recipients: list[str]):
    """Simulated email sending."""
    print(f"[FAKE EMAIL] Sending to {len(recipients)} recipients: {subject}")
    return f"Email sent to {len(recipients)} recipients"

def approve_review(review_id: str):
    """Manually approve a review."""
    try:
        response = requests.post(f"{API_BASE}/review/{review_id}/approve", headers=HEADERS)
        if response.status_code == 200:
            print(f"✓ Approved review {review_id}")
            return True
        else:
            print(f"✗ Failed to approve review {review_id}: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Error approving review {review_id}: {e}")
        return False

def deny_review(review_id: str):
    """Manually deny a review."""
    try:
        response = requests.post(f"{API_BASE}/review/{review_id}/deny", headers=HEADERS)
        if response.status_code == 200:
            print(f"✗ Denied review {review_id}")
            return True
        else:
            print(f"✗ Failed to deny review {review_id}: {response.text}")
            return False
    except Exception as e:
        print(f"✗ Error denying review {review_id}: {e}")
        return False

def get_review_status(review_id: str):
    """Get review status."""
    try:
        response = requests.get(f"{API_BASE}/review/{review_id}/result", headers=HEADERS)
        if response.status_code == 200:
            return response.json()
        else:
            return None
    except Exception as e:
        print(f"✗ Error getting review status {review_id}: {e}")
        return None

async def main():
    print("=== Testing Approval Flow with Manual Approval ===\n")
    
    # Scenario 1: Large payment - should require approval, then we approve it
    print("1. Testing large payment (will require approval):")
    try:
        result = await stripe_charge(60000, "cust_456")  # $600.00
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
        print("   This means approval was required but not granted within timeout")
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 2: Bulk email - should require approval, then we deny it
    print("2. Testing bulk email (will require approval):")
    try:
        recipients = [f"user{i}@example.com" for i in range(15)]
        result = await send_email("Marketing Campaign", "Buy now!", recipients)
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
        print("   This means approval was required but not granted within timeout")
    
    print("\n=== Test completed ===")
    print("\nNote: To manually approve/deny pending reviews, use:")
    print(f"curl -X POST {API_BASE}/review/<review_id>/approve -H 'X-API-Key: {API_KEY}'")
    print(f"curl -X POST {API_BASE}/review/<review_id>/deny -H 'X-API-Key: {API_KEY}'")

if __name__ == "__main__":
    asyncio.run(main())
