"""
MCP (Model Context Protocol) tool integration layer.
"""

from corporate_engineer.mcp.circuit_breaker import (
    CircuitBreaker,
    CircuitBreakerOpenError,
    CircuitState,
)
from corporate_engineer.mcp.client import (
    LocalMCPToolAdapter,
    MCPProtocolError,
    RemoteMCPSSEClient,
    StdioMCPClient,
)
from corporate_engineer.mcp.hub import MCPEnterpriseHub, MCPTransportUnavailableError
from corporate_engineer.mcp.server import CorporateEngineerMCPServer
from corporate_engineer.mcp.tool_handlers import CorporateToolHandlers
from corporate_engineer.mcp.tool_specs import TOOL_SPECS, ToolHandler

__all__ = [
    "TOOL_SPECS",
    "CircuitBreaker",
    "CircuitBreakerOpenError",
    "CircuitState",
    "CorporateEngineerMCPServer",
    "CorporateToolHandlers",
    "LocalMCPToolAdapter",
    "MCPEnterpriseHub",
    "MCPProtocolError",
    "MCPTransportUnavailableError",
    "RemoteMCPSSEClient",
    "StdioMCPClient",
    "ToolHandler",
]
