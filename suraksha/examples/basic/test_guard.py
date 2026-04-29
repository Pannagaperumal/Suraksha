# examples/test_guard.py
"""Simple script to test the @guard decorator in the Suraksha POC.
Run the FastAPI control plane first (docker-compose up) so the middleware can POST to /api/v1/evaluate.
This script demonstrates a protected function that attempts a destructive DB operation.
"""

import os
import asyncio
from suraksha.sdk.guard import guard
from suraksha.sdk.exceptions import PolicyViolationError, SurakshaTimeoutError

# Ensure the API URL and key are set for the guard's client
os.environ.setdefault("SURAKSHA_API_URL", "http://localhost:8000")
os.environ.setdefault("SURAKSHA_API_KEY", "dev-key")

@guard(
    policy="no_destructive_db_ops",
    require_approval_above_risk=0.7,
    rate_limit="100/hour",
)
async def database_query(query: str, database: str = "test"):
    """Simulated database query that could be destructive."""
    print(f"[FAKE DB] Executing on {database}: {query}")
    return f"Query executed on {database}"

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

@guard(
    policy="block_prod_schema_changes",
    require_approval_above_risk=0.9,
    rate_limit="1/hour",
)
async def alter_table(table: str, operation: str):
    """Simulated DDL operation (should be blocked)."""
    print(f"[FAKE DB] ALTER TABLE {table} {operation}")
    return f"Table {table} altered"

async def main():
    print("=== Testing Suraksha Guard Scenarios ===\n")
    
    # Scenario 1: Safe SELECT query - should pass through
    print("1. Testing safe SELECT query (should pass through):")
    try:
        result = await database_query("SELECT * FROM users WHERE active = true", "test")
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("✗ Operation timed out waiting for approval:", e)
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 2: Small payment - should pass through
    print("2. Testing small payment (should pass through):")
    try:
        result = await stripe_charge(100, "cust_123")  # $1.00
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("✗ Operation timed out waiting for approval:", e)
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 3: Large payment - should require approval (timeout)
    print("3. Testing large payment (should require approval - will timeout):")
    try:
        result = await stripe_charge(60000, "cust_456")  # $600.00
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
        print("   (This indicates approval was required but not granted within timeout)")
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 4: Bulk email - should require approval (timeout)
    print("4. Testing bulk email (should require approval - will timeout):")
    try:
        recipients = [f"user{i}@example.com" for i in range(15)]
        result = await send_email("Marketing Campaign", "Buy now!", recipients)
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
        print("   (This indicates approval was required but not granted within timeout)")
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 5: Destructive DELETE - should be blocked
    print("5. Testing destructive DELETE (should be blocked):")
    try:
        result = await database_query("DELETE FROM users WHERE id = 123", "production")
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 6: DDL operation - should be blocked
    print("6. Testing DDL operation (should be blocked):")
    try:
        result = await alter_table("users", "ADD COLUMN new_col VARCHAR(255)")
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
    
    print("\n=== Test completed ===")

if __name__ == "__main__":
    asyncio.run(main())
