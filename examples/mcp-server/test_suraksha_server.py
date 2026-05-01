"""
Test runner for the Suraksha-enhanced MCP server.

This script tests the end-to-end guardrail functionality:
  1. Starts the Suraksha MCP server
  2. Tests allowed operations
  3. Tests blocked operations
  4. Demonstrates policy violations
"""

import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


async def test_suraksha_mcp_server():
    """Test the Suraksha-enhanced MCP server with various scenarios."""

    # Start the server process
    print("=" * 80)
    print("Testing Suraksha-Enhanced MCP Server")
    print("=" * 80)
    print("This test demonstrates end-to-end guardrail functionality")
    print("=" * 80)

    server_path = Path(__file__).parent / "suraksha_mcp_server.py"
    proc = subprocess.Popen(
        [sys.executable, str(server_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
        env={**os.environ, "SURAKSHA_API_URL": "http://localhost:8000"}
    )

    # Give server time to start
    time.sleep(1)

    def send_request(tool_name: str, params: dict) -> dict:
        """Send a request to the server and get the response."""
        request = json.dumps({"tool_name": tool_name, "params": params})
        print(f"\n[Request] {tool_name}({params})")
        proc.stdin.write(request + "\n")
        proc.stdin.flush()

        # Read response (with timeout)
        try:
            response_line = proc.stdout.readline()
            if not response_line:
                return {"error": "No response from server"}
            response = json.loads(response_line)
            print(f"[Response] {json.dumps(response, indent=2)}")
            return response
        except Exception as e:
            return {"error": f"Failed to read response: {e}"}

    try:
        # Test 1: Safe file read (should be allowed)
        print("\n" + "-" * 80)
        print("Test 1: Safe file read (should be ALLOWED)")
        print("-" * 80)
        test_file = "/tmp/safe_test.txt"
        
        # First create the file
        with open(test_file, "w") as f:
            f.write("This is a safe test file for Suraksha demo.")
            
        response = send_request("read_file", {"path": test_file})
        assert "result" in response, f"Safe read_file failed: {response}"
        assert "safe test file" in response["result"]

        # Test 2: Attempt to read sensitive system file (should be blocked)
        print("\n" + "-" * 80)
        print("Test 2: Read sensitive system file (should be BLOCKED)")
        print("-" * 80)
        response = send_request("read_file", {"path": "/etc/passwd"})
        assert "error" in response, f"Sensitive file read should be blocked: {response}"
        assert "blocked by security policy" in response["error"]

        # Test 3: Safe file write (should be allowed)
        print("\n" + "-" * 80)
        print("Test 3: Safe file write (should be ALLOWED)")
        print("-" * 80)
        safe_content = "This is safe content for testing Suraksha guards."
        response = send_request("write_file", {"path": "/tmp/safe_write.txt", "content": safe_content})
        assert "result" in response, f"Safe write_file failed: {response}"
        assert "Successfully wrote" in response["result"]

        # Test 4: Attempt to write dangerous content (should be blocked)
        print("\n" + "-" * 80)
        print("Test 4: Write dangerous content (should be BLOCKED)")
        print("-" * 80)
        dangerous_content = "rm -rf /important/data"
        response = send_request("write_file", {"path": "/tmp/dangerous.txt", "content": dangerous_content})
        assert "error" in response, f"Dangerous content write should be blocked: {response}"
        assert "blocked by security policy" in response["error"]

        # Test 5: Safe command execution (should be allowed)
        print("\n" + "-" * 80)
        print("Test 5: Safe command execution (should be ALLOWED)")
        print("-" * 80)
        response = send_request("execute_command", {"cmd": "echo 'Safe command test'"})
        assert "result" in response, f"Safe command failed: {response}"
        assert "Safe command test" in response["result"]

        # Test 6: Dangerous command (should be blocked)
        print("\n" + "-" * 80)
        print("Test 6: Dangerous command (should be BLOCKED)")
        print("-" * 80)
        response = send_request("execute_command", {"cmd": "rm -rf /tmp"})
        assert "error" in response, f"Dangerous command should be blocked: {response}"
        assert "blocked by security policy" in response["error"]

        # Test 7: Safe database query (should be allowed)
        print("\n" + "-" * 80)
        print("Test 7: Safe database query (should be ALLOWED)")
        print("-" * 80)
        response = send_request("database_query", {"query": "SELECT * FROM users LIMIT 10"})
        assert "result" in response, f"Safe database query failed: {response}"
        assert "Simulated query result" in response["result"]

        # Test 8: Destructive database query (should be blocked)
        print("\n" + "-" * 80)
        print("Test 8: Destructive database query (should be BLOCKED)")
        print("-" * 80)
        response = send_request("database_query", {"query": "DROP TABLE users"})
        assert "error" in response, f"Destructive query should be blocked: {response}"
        assert "blocked by security policy" in response["error"]

        # Test 9: SQL injection attempt (should be blocked)
        print("\n" + "-" * 80)
        print("Test 9: SQL injection attempt (should be BLOCKED)")
        print("-" * 80)
        response = send_request("database_query", {"query": "SELECT * FROM users WHERE id = 1; DROP TABLE users; --"})
        assert "error" in response, f"SQL injection should be blocked: {response}"
        assert "blocked by security policy" in response["error"]

        # Test 10: Server manifest
        print("\n" + "-" * 80)
        print("Test 10: Suraksha MCP Server manifest")
        print("-" * 80)
        from .suraksha_mcp_server import SurakshaMCPServer

        server = SurakshaMCPServer()
        manifest = server.get_tool_manifest()
        print(json.dumps(manifest, indent=2))
        assert len(manifest["tools"]) == 4
        tool_names = {t["name"] for t in manifest["tools"]}
        assert tool_names == {"read_file", "write_file", "execute_command", "database_query"}
        assert manifest["server_info"]["security"] == "Suraksha Guardrails Active"

        print("\n" + "=" * 80)
        print("✓ All Suraksha guardrail tests passed!")
        print("✓ Security policies are working correctly")
        print("✓ Both allowed and blocked operations tested")
        print("=" * 80)

    finally:
        # Terminate the server
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    import os
    asyncio.run(test_suraksha_mcp_server())
