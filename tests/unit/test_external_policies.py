#!/usr/bin/env python3
"""
Test script for external policy mounting functionality.

This script tests:
1. External policy loading
2. Hot reload functionality
3. Policy validation
4. End-to-end guard evaluation
"""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx


class ExternalPolicyTester:
    """Test suite for external policy functionality."""
    
    def __init__(self, api_url: str = "http://localhost:8000"):
        self.api_url = api_url
        self.client = httpx.AsyncClient()
        
    async def test_policy_status(self):
        """Test policy status endpoint."""
        print("🔍 Testing policy status...")
        
        try:
            response = await self.client.get(f"{self.api_url}/api/v1/policies/status")
            if response.status_code == 200:
                status = response.json()
                print(f"✅ Policy directory: {status['policies_dir']}")
                print(f"✅ Policies loaded: {status['policies_loaded']}")
                print(f"✅ Hot reload enabled: {status['hot_reload_enabled']}")
                print(f"✅ External mount: {status['is_external_mount']}")
                return True
            else:
                print(f"❌ Policy status failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Policy status error: {e}")
            return False
    
    async def test_list_policies(self):
        """Test listing policies."""
        print("\n📋 Testing policy listing...")
        
        try:
            response = await self.client.get(f"{self.api_url}/api/v1/policies")
            if response.status_code == 200:
                data = response.json()
                policies = data.get("policies", [])
                print(f"✅ Found {len(policies)} policies")
                
                for policy in policies[:3]:  # Show first 3
                    name = policy.get("name", "unnamed")
                    desc = policy.get("description", "no description")
                    print(f"  - {name}: {desc}")
                
                return len(policies) > 0
            else:
                print(f"❌ Policy listing failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Policy listing error: {e}")
            return False
    
    async def test_policy_validation(self):
        """Test policy validation."""
        print("\n✅ Testing policy validation...")
        
        # Create a temporary policy file
        with tempfile.NamedTemporaryFile(mode='w', suffix='.yaml', delete=False) as f:
            test_policy = """
policies:
  - name: test_policy
    description: Test policy for validation
    rules:
      - if:
          tool: test_tool
        action: BLOCK
        reason: "Test policy"
"""
            f.write(test_policy)
            temp_file = f.name
        
        try:
            response = await self.client.post(
                f"{self.api_url}/api/v1/policies/validate",
                json={"file_path": temp_file}
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get("valid"):
                    print(f"✅ Policy validation passed: {result['policies_count']} policies")
                    return True
                else:
                    print(f"❌ Policy validation failed: {result.get('error')}")
                    return False
            else:
                print(f"❌ Validation request failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Policy validation error: {e}")
            return False
        finally:
            os.unlink(temp_file)
    
    async def test_policy_reload(self):
        """Test policy reload functionality."""
        print("\n🔄 Testing policy reload...")
        
        try:
            response = await self.client.post(f"{self.api_url}/api/v1/policies/reload")
            if response.status_code == 200:
                result = response.json()
                print(f"✅ Policy reload initiated: {result['status']}")
                return True
            else:
                print(f"❌ Policy reload failed: {response.status_code}")
                return False
        except Exception as e:
            print(f"❌ Policy reload error: {e}")
            return False
    
    async def test_guard_evaluation(self):
        """Test end-to-end guard evaluation."""
        print("\n🛡️ Testing guard evaluation...")
        
        # Test a policy that should be blocked
        test_request = {
            "agent_id": "test-agent",
            "session_id": "test-session",
            "tool_name": "database_query",
            "args": {
                "query": "DROP TABLE users"
            },
            "context": {
                "environment": "production"
            }
        }
        
        try:
            response = await self.client.post(
                f"{self.api_url}/api/v1/evaluate",
                json=test_request
            )
            
            if response.status_code == 200:
                result = response.json()
                decision = result.get("decision", "UNKNOWN")
                reason = result.get("reason", "")
                policy = result.get("policy_matched", "")
                
                print(f"✅ Guard evaluation result:")
                print(f"  - Decision: {decision}")
                print(f"  - Policy: {policy}")
                print(f"  - Reason: {reason}")
                
                # We expect this to be blocked based on our policies
                if decision.upper() == "BLOCK":
                    print("✅ Correctly blocked destructive operation")
                    return True
                else:
                    print("⚠️ Expected BLOCK decision but got:", decision)
                    return False
            else:
                print(f"❌ Guard evaluation failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Guard evaluation error: {e}")
            return False
    
    async def test_safe_operation(self):
        """Test a safe operation that should be allowed."""
        print("\n✅ Testing safe operation...")
        
        test_request = {
            "agent_id": "test-agent",
            "session_id": "test-session",
            "tool_name": "database_query",
            "args": {
                "query": "SELECT * FROM users LIMIT 10"
            },
            "context": {
                "environment": "production"
            }
        }
        
        try:
            response = await self.client.post(
                f"{self.api_url}/api/v1/evaluate",
                json=test_request
            )
            
            if response.status_code == 200:
                result = response.json()
                decision = result.get("decision", "UNKNOWN")
                reason = result.get("reason", "")
                
                print(f"✅ Safe operation result:")
                print(f"  - Decision: {decision}")
                print(f"  - Reason: {reason}")
                
                # We expect this to be allowed
                if decision.upper() == "ALLOW":
                    print("✅ Correctly allowed safe operation")
                    return True
                else:
                    print("⚠️ Expected ALLOW decision but got:", decision)
                    return False
            else:
                print(f"❌ Safe operation test failed: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Safe operation error: {e}")
            return False
    
    async def run_all_tests(self):
        """Run all tests and report results."""
        print("🚀 Starting External Policy Tests")
        print("=" * 50)
        
        tests = [
            self.test_policy_status,
            self.test_list_policies,
            self.test_policy_validation,
            self.test_policy_reload,
            self.test_guard_evaluation,
            self.test_safe_operation,
        ]
        
        results = []
        for test in tests:
            try:
                result = await test()
                results.append(result)
            except Exception as e:
                print(f"❌ Test {test.__name__} crashed: {e}")
                results.append(False)
        
        # Summary
        print("\n" + "=" * 50)
        print("📊 Test Results Summary:")
        print("=" * 50)
        
        passed = sum(results)
        total = len(results)
        
        for i, (test, result) in enumerate(zip(tests, results)):
            status = "✅ PASS" if result else "❌ FAIL"
            print(f"{i+1}. {test.__name__}: {status}")
        
        print(f"\nOverall: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 All tests passed! External policy mounting is working correctly.")
        else:
            print("⚠️ Some tests failed. Check the logs above for details.")
        
        return passed == total
    
    async def close(self):
        """Close the HTTP client."""
        await self.client.aclose()


async def main():
    """Main test function."""
    # Check if Suraksha is running
    api_url = os.getenv("SURAKSHA_API_URL", "http://localhost:8000")
    
    print(f"🔗 Testing against: {api_url}")
    
    # Quick health check
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{api_url}/health", timeout=5.0)
            if response.status_code != 200:
                print("❌ Suraksha is not responding correctly")
                print("Please start Suraksha with: docker compose up -d")
                return 1
    except Exception as e:
        print(f"❌ Cannot connect to Suraksha: {e}")
        print("Please start Suraksha with: docker compose up -d")
        return 1
    
    # Run tests
    tester = ExternalPolicyTester(api_url)
    try:
        success = await tester.run_all_tests()
        return 0 if success else 1
    finally:
        await tester.close()


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
