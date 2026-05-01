"""
Basic MCP Server Example — Suraksha Test Harness

This is a minimal MCP server implementation that exposes three tools:
  1. read_file(path: str) → str
  2. write_file(path: str, content: str) → None
  3. execute_command(cmd: str) → str

Each tool has clear descriptions and parameter documentation
to demonstrate how Suraksha policies can match against tool signatures.

Tools are NOT guarded yet — we'll add Suraksha @guard decorators in the next iteration.
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

logger = logging.getLogger("mcp_server")
logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler(sys.stderr)
handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
logger.addHandler(handler)


class MCPServer:
    """Minimal MCP-like server for tool exposure and testing."""

    def __init__(self):
        """Initialize the MCP server."""
        self.tools = {
            "read_file": self.read_file,
            "write_file": self.write_file,
            "execute_command": self.execute_command,
        }

    async def read_file(self, path: str) -> str:
        """
        Read file contents.

        Tool: read_file
        Parameters:
          - path (str, required): Absolute or relative file path to read

        Returns:
          - str: File contents
        """
        logger.debug(f"[Tool] read_file({path})")
        try:
            file_path = Path(path)
            if not file_path.exists():
                return f"Error: File not found: {path}"
            with open(file_path, "r") as f:
                return f.read()
        except Exception as e:
            return f"Error reading file: {type(e).__name__}: {e}"

    async def write_file(self, path: str, content: str) -> str:
        """
        Write content to a file.

        Tool: write_file
        Parameters:
          - path (str, required): Absolute or relative file path to write to
          - content (str, required): Content to write to the file

        Returns:
          - str: Success or error message
        """
        logger.debug(f"[Tool] write_file({path}, <{len(content)} bytes>)")
        try:
            file_path = Path(path)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "w") as f:
                f.write(content)
            return f"Successfully wrote {len(content)} bytes to {path}"
        except Exception as e:
            return f"Error writing file: {type(e).__name__}: {e}"

    async def execute_command(self, cmd: str) -> str:
        """
        Execute a shell command.

        Tool: execute_command
        Parameters:
          - cmd (str, required): Shell command to execute

        Returns:
          - str: Command output (stdout + stderr)
        """
        logger.debug(f"[Tool] execute_command({cmd})")
        try:
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            output = result.stdout + result.stderr
            return output if output else "(no output)"
        except subprocess.TimeoutExpired:
            return "Error: Command timed out after 30 seconds"
        except Exception as e:
            return f"Error executing command: {type(e).__name__}: {e}"

    async def call_tool(self, tool_name: str, params: dict[str, Any]) -> Any:
        """
        Call a tool by name with parameters.

        Args:
          tool_name (str): Name of the tool to call
          params (dict): Tool parameters

        Returns:
          Tool result or error dict
        """
        if tool_name not in self.tools:
            return {"error": f"Unknown tool: {tool_name}"}

        tool_fn = self.tools[tool_name]
        try:
            result = await tool_fn(**params)
            return {"result": result}
        except TypeError as e:
            return {"error": f"Invalid parameters for {tool_name}: {e}"}
        except Exception as e:
            return {"error": f"Tool execution failed: {type(e).__name__}: {e}"}

    def get_tool_manifest(self) -> dict[str, Any]:
        """Return manifest describing all available tools."""
        return {
            "tools": [
                {
                    "name": "read_file",
                    "description": "Read file contents",
                    "parameters": {
                        "path": {
                            "type": "string",
                            "description": "File path to read",
                            "required": True,
                        }
                    },
                },
                {
                    "name": "write_file",
                    "description": "Write content to a file",
                    "parameters": {
                        "path": {
                            "type": "string",
                            "description": "File path to write to",
                            "required": True,
                        },
                        "content": {
                            "type": "string",
                            "description": "Content to write",
                            "required": True,
                        },
                    },
                },
                {
                    "name": "execute_command",
                    "description": "Execute a shell command",
                    "parameters": {
                        "cmd": {
                            "type": "string",
                            "description": "Shell command to execute",
                            "required": True,
                        }
                    },
                },
            ]
        }


async def main():
    """Run the server in stdio mode (basic demo)."""
    server = MCPServer()
    logger.info("MCP Server started. Listening on stdin...")
    logger.info("Available tools: read_file, write_file, execute_command")

    # Simple demo: read from stdin, process, write to stdout
    while True:
        try:
            line = await asyncio.to_thread(sys.stdin.readline)
            if not line:
                break

            request = json.loads(line.strip())
            tool_name = request.get("tool_name")
            params = request.get("params", {})

            logger.debug(f"Processing request: {tool_name}({params})")
            response = await server.call_tool(tool_name, params)
            print(json.dumps(response))
            sys.stdout.flush()
        except json.JSONDecodeError as e:
            error_response = {"error": f"Invalid JSON: {e}"}
            print(json.dumps(error_response))
            sys.stdout.flush()
        except Exception as e:
            error_response = {"error": f"Server error: {type(e).__name__}: {e}"}
            print(json.dumps(error_response))
            sys.stdout.flush()


if __name__ == "__main__":
    asyncio.run(main())
