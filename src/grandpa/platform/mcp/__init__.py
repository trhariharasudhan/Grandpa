"""MCP (Model Context Protocol) layer for Grandpa."""

from grandpa.platform.mcp.bridge import execute_tool, list_tools, tool_diagnostics
from grandpa.platform.mcp.client import MCPClient
from grandpa.platform.mcp.protocol import (
    MCPError,
    MCPNotification,
    MCPRequest,
    MCPResponse,
)
from grandpa.platform.mcp.server import MCPServer
from grandpa.platform.mcp.transport import (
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
