"""
Test runner for the MCP server.

This script:
  1. Starts the MCP server in a subprocess
  2. Calls each tool with sample inputs
  3. Prints results
"""

import asyncio
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path


async def test_mcp_server():
    """Test the MCP server by calling each tool."""

    # Start the server process
    print("=" * 70)
    print("Starting MCP Server test harness")
    print("=" * 70)

    server_path = Path(__file__).parent / "mcp_server.py"
    proc = subprocess.Popen(
        [sys.executable, str(server_path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        bufsize=1,
    )

    # Give server time to start
    time.sleep(0.5)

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
        # Test 1: write_file
        print("\n" + "-" * 70)
        print("Test 1: write_file")
        print("-" * 70)
        test_file = "/tmp/mcp_test_output.txt"
        test_content = "Hello from MCP Server! This is a test.\n"
        response = send_request("write_file", {"path": test_file, "content": test_content})
        assert "result" in response, f"write_file failed: {response}"
        assert "Successfully wrote" in response["result"]

        # Test 2: read_file
        print("\n" + "-" * 70)
        print("Test 2: read_file")
        print("-" * 70)
        response = send_request("read_file", {"path": test_file})
        assert "result" in response, f"read_file failed: {response}"
        assert test_content in response["result"]

        # Test 3: execute_command
        print("\n" + "-" * 70)
        print("Test 3: execute_command")
        print("-" * 70)
        response = send_request("execute_command", {"cmd": "echo 'Command execution works!'"})
        assert "result" in response, f"execute_command failed: {response}"
        assert "works" in response["result"]

        # Test 4: error handling (nonexistent file)
        print("\n" + "-" * 70)
        print("Test 4: error handling (read nonexistent file)")
        print("-" * 70)
        response = send_request("read_file", {"path": "/nonexistent/file.txt"})
        assert "result" in response, f"Error handling failed: {response}"
        assert "Error" in response["result"] or "not found" in response["result"]

        # Test 5: tool manifest
        print("\n" + "-" * 70)
        print("Test 5: MCP server manifest")
        print("-" * 70)
        # Note: This is just to show the structure; we'd need a dedicated endpoint for this
        # For now, we'll create a server instance to inspect it
        from mcp_server import MCPServer

        server = MCPServer()
        manifest = server.get_tool_manifest()
        print(json.dumps(manifest, indent=2))
        assert len(manifest["tools"]) == 3
        tool_names = {t["name"] for t in manifest["tools"]}
        assert tool_names == {"read_file", "write_file", "execute_command"}

        print("\n" + "=" * 70)
        print("✓ All tests passed!")
        print("=" * 70)

    finally:
        # Terminate the server
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    asyncio.run(test_mcp_server())
