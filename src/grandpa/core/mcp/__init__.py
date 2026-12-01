"""MCP: Grandpa calls tools on MCP servers the user configured (``grandpa mcp``),
and lists its own skills in MCP's tool shape."""

from grandpa.core.mcp.bridge import execute_tool, list_tools, tool_diagnostics
from grandpa.core.mcp.client import McpClient, McpError, McpTimeout, StdioChannel

__all__ = [
    "McpClient",
    "McpError",
    "McpTimeout",
    "StdioChannel",
    "execute_tool",
    "list_tools",
    "tool_diagnostics",
]
