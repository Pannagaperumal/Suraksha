"""
Suraksha-Enhanced MCP Server Example

This MCP server demonstrates end-to-end Suraksha guardrail integration:
  1. read_file(path: str) → str - Protected with file access policies
  2. write_file(path: str, content: str) → None - Protected with write policies  
  3. execute_command(cmd: str) → str - Protected with command execution policies
  4. database_query(query: str) → str - Protected with database security policies

Each tool is wrapped with @guard decorators that enforce security policies
before allowing execution.
"""

import asyncio
import json
import logging
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

# Import Suraksha components
try:
    from src.suraksha.sdk.guard import guard, set_agent_context
    from src.suraksha.sdk.exceptions import PolicyViolationError
except ImportError:
    print("Error: Suraksha SDK not installed. Install with: pip install -e .")
    sys.exit(1)

logger = logging.getLogger("suraksha_mcp_server")
logger.setLevel(logging.DEBUG)
handler = logging.StreamHandler(sys.stderr)
handler.setFormatter(logging.Formatter("[%(name)s] %(levelname)s: %(message)s"))
logger.addHandler(handler)


class SurakshaMCPServer:
    """MCP server with Suraksha security integration."""

    def __init__(self, agent_id: str = "mcp-server-demo"):
        """Initialize the Suraksha-enhanced MCP server."""
        self.agent_id = agent_id
        self.session_id = None
        
        # Set agent context for all @guard calls
        set_agent_context(self.agent_id)
        
        self.tools = {
            "read_file": self.read_file,
            "write_file": self.write_file,
            "execute_command": self.execute_command,
            "database_query": self.database_query,
        }

    @guard(
        policy="file_access_security",
        require_approval_above_risk=0.6,
        extra_context={"tool_category": "file_operations"}
    )
    async def read_file(self, path: str) -> str:
        """
        Read file contents with security checks.

        Tool: read_file
        Parameters:
          - path (str, required): Absolute or relative file path to read

        Returns:
          - str: File contents
        """
        logger.debug(f"[Tool] read_file({path})")
        try:
            file_path = Path(path)
            
            # Security: Prevent reading sensitive system files
            restricted_paths = ['/etc/passwd', '/etc/shadow', '/etc/hosts']
            if any(str(file_path).startswith(restricted) for restricted in restricted_paths):
                return "Error: Access to sensitive system files is blocked by security policy"
                
            if not file_path.exists():
                return f"Error: File not found: {path}"
                
            with open(file_path, "r") as f:
                content = f.read()
                
            # Log the access for audit
            logger.info(f"[AUDIT] File read successfully: {path} ({len(content)} bytes)")
            return content
            
        except Exception as e:
            logger.error(f"[ERROR] Failed to read file {path}: {e}")
            return f"Error reading file: {type(e).__name__}: {e}"

    @guard(
        policy="file_write_protection", 
        require_approval_above_risk=0.7,
        extra_context={"tool_category": "file_operations", "destructive": True}
    )
    async def write_file(self, path: str, content: str) -> str:
        """
        Write content to a file with security checks.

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
            
            # Security: Prevent writing to critical system directories
            critical_dirs = ['/bin', '/sbin', '/usr/bin', '/usr/sbin', '/etc', '/boot']
            if any(str(file_path).startswith(critical_dir) for critical_dir in critical_dirs):
                return "Error: Writing to system directories is blocked by security policy"
                
            # Security: Check for potentially dangerous content
            dangerous_patterns = ['rm -rf', 'sudo rm', 'chmod 777', 'chown root']
            if any(pattern in content for pattern in dangerous_patterns):
                return "Error: Content contains potentially dangerous commands blocked by security policy"
                
            file_path.parent.mkdir(parents=True, exist_ok=True)
            with open(file_path, "w") as f:
                f.write(content)
                
            # Log the write for audit
            logger.info(f"[AUDIT] File written successfully: {path} ({len(content)} bytes)")
            return f"Successfully wrote {len(content)} bytes to {path}"
            
        except Exception as e:
            logger.error(f"[ERROR] Failed to write file {path}: {e}")
            return f"Error writing file: {type(e).__name__}: {e}"

    @guard(
        policy="command_execution_security",
        require_approval_above_risk=0.8,
        extra_context={"tool_category": "system_commands", "destructive": True}
    )
    async def execute_command(self, cmd: str) -> str:
        """
        Execute a shell command with security checks.

        Tool: execute_command
        Parameters:
          - cmd (str, required): Shell command to execute

        Returns:
          - str: Command output (stdout + stderr)
        """
        logger.debug(f"[Tool] execute_command({cmd})")
        try:
            # Security: Block dangerous commands
            dangerous_commands = [
                'rm -rf /', 'sudo rm', 'dd if=/dev/zero', 'mkfs', 
                'format', 'fdisk', 'shutdown', 'reboot', 'halt'
            ]
            
            if any(dangerous in cmd.lower() for dangerous in dangerous_commands):
                return "Error: Dangerous command blocked by security policy"
                
            # Security: Limit command execution time and resources
            result = subprocess.run(
                cmd,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30,
            )
            
            output = result.stdout + result.stderr
            
            # Log the command execution for audit
            logger.info(f"[AUDIT] Command executed: '{cmd}' (exit code: {result.returncode})")
            return output if output else "(no output)"
            
        except subprocess.TimeoutExpired:
            logger.error(f"[ERROR] Command timed out: {cmd}")
            return "Error: Command timed out after 30 seconds"
        except Exception as e:
            logger.error(f"[ERROR] Failed to execute command '{cmd}': {e}")
            return f"Error executing command: {type(e).__name__}: {e}"

    @guard(
        policy="database_security",
        require_approval_above_risk=0.6,
        extra_context={"tool_category": "database_operations"}
    )
    async def database_query(self, query: str) -> str:
        """
        Execute a database query with security checks.

        Tool: database_query
        Parameters:
          - query (str, required): SQL query to execute

        Returns:
          - str: Query results or error message
        """
        logger.debug(f"[Tool] database_query({query})")
        try:
            # Security: Block destructive SQL operations
            destructive_patterns = [
                'DROP', 'DELETE', 'TRUNCATE', 'UPDATE', 'INSERT',
                'ALTER', 'CREATE', 'GRANT', 'REVOKE'
            ]
            
            query_upper = query.upper().strip()
            if any(pattern in query_upper for pattern in destructive_patterns):
                return "Error: Destructive SQL operations are blocked by security policy"
                
            # Security: Check for SQL injection patterns
            injection_patterns = ["'", '"', ';', '--', '/*', '*/', 'xp_', 'sp_']
            if any(pattern in query.upper() for pattern in injection_patterns):
                return "Error: Potential SQL injection detected and blocked by security policy"
                
            # For demo purposes, simulate a database response
            if query.upper().startswith('SELECT'):
                logger.info(f"[AUDIT] Safe SELECT query executed: {query}")
                return "Simulated query result: This would return data from the database"
            else:
                return "Error: Only SELECT queries are allowed in this demo"
                
        except Exception as e:
            logger.error(f"[ERROR] Database query failed: {query} - {e}")
            return f"Database query error: {type(e).__name__}: {e}"

    async def call_tool(self, tool_name: str, params: dict[str, Any]) -> Any:
        """
        Call a tool by name with parameters, with Suraksha protection.

        Args:
          tool_name (str): Name of the tool to call
          params (dict): Tool parameters

        Returns:
          Tool result or error dict
        """
        logger.info(f"[CALL] Tool invocation: {tool_name}({params})")
        
        if tool_name not in self.tools:
            return {"error": f"Unknown tool: {tool_name}"}

        tool_fn = self.tools[tool_name]
        try:
            result = await tool_fn(**params)
            logger.info(f"[SUCCESS] Tool {tool_name} completed successfully")
            return {"result": result}
        except PolicyViolationError as e:
            logger.warning(f"[BLOCKED] Tool {tool_name} blocked by Suraksha: {e.reason}")
            return {
                "error": f"Blocked by security policy: {e.reason}",
                "policy_violation": True,
                "risk_score": getattr(e, 'risk_score', None),
                "policy_name": getattr(e, 'policy_name', None)
            }
        except TypeError as e:
            logger.error(f"[ERROR] Invalid parameters for {tool_name}: {e}")
            return {"error": f"Invalid parameters for {tool_name}: {e}"}
        except Exception as e:
            logger.error(f"[ERROR] Tool execution failed for {tool_name}: {e}")
            return {"error": f"Tool execution failed: {type(e).__name__}: {e}"}

    def get_tool_manifest(self) -> dict[str, Any]:
        """Return manifest describing all available tools."""
        return {
            "server_info": {
                "name": "Suraksha-Enhanced MCP Server",
                "version": "1.0.0",
                "security": "Suraksha Guardrails Active",
                "agent_id": self.agent_id
            },
            "tools": [
                {
                    "name": "read_file",
                    "description": "Read file contents (protected by Suraksha)",
                    "parameters": {
                        "path": {
                            "type": "string",
                            "description": "File path to read",
                            "required": True,
                        }
                    },
                    "security": "file_access_security policy"
                },
                {
                    "name": "write_file",
                    "description": "Write content to a file (protected by Suraksha)",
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
                    "security": "file_write_protection policy"
                },
                {
                    "name": "execute_command",
                    "description": "Execute a shell command (protected by Suraksha)",
                    "parameters": {
                        "cmd": {
                            "type": "string",
                            "description": "Shell command to execute",
                            "required": True,
                        }
                    },
                    "security": "command_execution_security policy"
                },
                {
                    "name": "database_query",
                    "description": "Execute a database query (protected by Suraksha)",
                    "parameters": {
                        "query": {
                            "type": "string",
                            "description": "SQL query to execute",
                            "required": True,
                        }
                    },
                    "security": "database_security policy"
                },
            ]
        }


async def main():
    """Run the Suraksha-enhanced MCP server."""
    # Check for required environment variables
    if not os.getenv("SURAKSHA_API_URL"):
        print("Error: SURAKSHA_API_URL environment variable not set")
        print("Set it with: export SURAKSHA_API_URL=http://localhost:8000")
        sys.exit(1)
        
    server = SurakshaMCPServer()
    logger.info("Suraksha-Enhanced MCP Server started")
    logger.info(f"Agent ID: {server.agent_id}")
    logger.info("Available tools: read_file, write_file, execute_command, database_query")
    logger.info("All tools are protected by Suraksha security policies")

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
