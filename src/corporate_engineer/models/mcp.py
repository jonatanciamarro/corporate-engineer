"""Mcp DTOs of corporate-engineer, re-exported by ``corporate_engineer.models``.

Split by domain for IMP-0072 / ADR-061; the package ``__init__`` preserves the full
historical import surface.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from pydantic import Field

from corporate_engineer.models.base import _FrozenDTO


class MCPToolCall(_FrozenDTO):
    server_name: str
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)


class MCPToolResult(_FrozenDTO):
    tool_name: str
    is_error: bool
    content: str


class MCPTransportKind(str, Enum):
    """Resolved transport backing a hub server (IMP-0061 / ADR-056)."""

    STDIO = "STDIO"
    SSE = "SSE"
    IN_PROCESS = "IN_PROCESS"
    UNAVAILABLE = "UNAVAILABLE"


class MCPServerDefinition(_FrozenDTO):
    command: str | None = None
    args: list[str] = Field(default_factory=list)
    env: dict[str, str] = Field(default_factory=dict)
    transport: str = "stdio"  # stdio | sse
    url: str | None = None
    bearer_token: str | None = None
    enabled: bool = True
    max_failures: int = 3
    reset_timeout_seconds: float = 30.0


class MCPConfigFile(_FrozenDTO):
    mcpServers: dict[str, MCPServerDefinition] = Field(default_factory=dict)


class MCPNamespacedTool(_FrozenDTO):
    server_name: str
    tool_name: str
    namespaced_name: str
    description: str = ""
    input_schema: dict[str, Any] = Field(default_factory=dict)


class MCPHubStatus(_FrozenDTO):
    total_servers: int = 0
    active_servers: list[str] = Field(default_factory=list)
    circuit_states: dict[str, str] = Field(default_factory=dict)
    total_tools: int = 0
    tools_by_server: dict[str, int] = Field(default_factory=dict)
    transport_kinds: dict[str, str] = Field(
        default_factory=dict, description="Resolved transport per server (IMP-0061)"
    )
    unavailable_servers: list[str] = Field(
        default_factory=list, description="Servers without any real transport"
    )


class MCPServerToolSpec(_FrozenDTO):
    """Specification for a single tool exposed by CorporateEngineerMCPServer."""

    name: str = Field(description="MCP tool identifier")
    description: str = Field(description="Human/agent-readable tool purpose")
    mutating: bool = Field(default=False, description="Whether the tool can modify workspace files")
    input_schema: dict[str, Any] = Field(
        default_factory=dict, description="JSON Schema defining expected tool arguments"
    )


class MCPServerCapabilitiesReport(_FrozenDTO):
    """Runtime capability report for CorporateEngineerMCPServer."""

    server_name: str = Field(default="corporate-engineer-mcp", description="MCP server identifier")
    protocol_version: str = Field(
        default="2024-11-05", description="Supported MCP JSON-RPC protocol version"
    )
    workspace_root: str = Field(description="Confined absolute workspace root")
    allow_mutations: bool = Field(default=False, description="Whether mutating tools are enabled")
    registered_tools: list[str] = Field(
        default_factory=list, description="Tool names exposed under current policy"
    )
