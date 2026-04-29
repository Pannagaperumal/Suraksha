# examples/test_blocking.py
"""Test script to demonstrate immediate blocking without approval flow."""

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
    policy="block_prod_schema_changes",
    require_approval_above_risk=0.9,
    rate_limit="1/hour",
)
async def alter_table(table: str, operation: str):
    """Simulated DDL operation (should be blocked)."""
    print(f"[FAKE DB] ALTER TABLE {table} {operation}")
    return f"Table {table} altered"

async def main():
    print("=== Testing Blocking Scenarios (No Approval Required) ===\n")
    
    # Scenario 1: Safe SELECT query - should pass through
    print("1. Testing safe SELECT query (should pass through):")
    try:
        result = await database_query("SELECT * FROM users WHERE active = true", "test")
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 2: Destructive DELETE - should be blocked immediately
    print("2. Testing destructive DELETE (should be blocked immediately):")
    try:
        result = await database_query("DELETE FROM users WHERE id = 123", "production")
        print("✓ Function succeeded with result:", result)
    except PolicyViolationError as e:
        print("✗ Policy violation blocked the call:", e)
    except SurakshaTimeoutError as e:
        print("⏰ Operation timed out waiting for approval:", e)
    
    print("\n" + "="*50 + "\n")
    
    # Scenario 3: DDL operation - should be blocked immediately
    print("3. Testing DDL operation (should be blocked immediately):")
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
