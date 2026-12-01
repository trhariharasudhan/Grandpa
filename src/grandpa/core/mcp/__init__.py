"""MCP (Model Context Protocol) layer for Grandpa."""

from grandpa.core.mcp.bridge import execute_tool, list_tools, tool_diagnostics
from grandpa.core.mcp.client import MCPClient
from grandpa.core.mcp.protocol import (
    MCPError,
    MCPNotification,
    MCPRequest,
    MCPResponse,
)
from grandpa.core.mcp.server import MCPServer
from grandpa.core.mcp.transport import (
    InProcessTransport,
    MCPTransport,
    SSETransport,
    StdioTransport,
    StreamableHTTPTransport,
)

__all__ = [
    "MCPClient",
    "MCPError",
    "MCPNotification",
    "MCPRequest",
    "MCPResponse",
    "MCPServer",
    "MCPTransport",
    "execute_tool",
    "InProcessTransport",
    "list_tools",
    "SSETransport",
    "StdioTransport",
    "StreamableHTTPTransport",
    "tool_diagnostics",
]
