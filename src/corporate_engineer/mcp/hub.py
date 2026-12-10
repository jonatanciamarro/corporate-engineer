"""
MCP Enterprise Hub & Tool Multiplexer (.mcp.json multi-server pools) (IMP-0011).
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from collections.abc import Callable
from pathlib import Path
from typing import Any

from corporate_engineer.mcp.circuit_breaker import CircuitBreaker
from corporate_engineer.mcp.client import (
    MCPProtocolError,
    RemoteMCPSSEClient,
    StdioMCPClient,
)
from corporate_engineer.models import (
    MCPConfigFile,
    MCPHubStatus,
    MCPNamespacedTool,
    MCPServerDefinition,
    MCPToolResult,
    MCPTransportKind,
)

logger = logging.getLogger(__name__)


class MCPTransportUnavailableError(RuntimeError):
    """Raised when a hub server has no real transport backing its tools."""


class MCPEnterpriseHub:
    """Hub corporativo unificado para orquestação de múltiplos servidores MCP."""

    def __init__(
        self,
        config_path: str | Path | None = None,
        router: Any | None = None,
        workspace_root: str | Path = ".",
    ) -> None:
        self._lock: threading.RLock = threading.RLock()
        self.servers: dict[str, MCPServerDefinition] = {}
        self.circuit_breakers: dict[str, CircuitBreaker] = {}
        self.handlers: dict[str, Callable[[str, dict[str, Any]], Any]] = {}
        self.tools: dict[str, MCPNamespacedTool] = {}
        self.transports: dict[str, Any] = {}
        self.transport_kinds: dict[str, str] = {}
        self.workspace_root: Path = Path(workspace_root).resolve()
        self._router: Any | None = router

        if config_path:
            self.load_config(config_path)

    def load_config(self, config_source: str | Path | dict[str, Any]) -> None:
        """Carrega e instancia servidores definidos em arquivo .mcp.json ou dicionário."""
        raw_data: dict[str, Any]
        if isinstance(config_source, (str, Path)):
            path = Path(config_source).resolve()
            if not path.exists():
                raise FileNotFoundError(f"Arquivo de configuração MCP não encontrado: {path}")
            raw_data = json.loads(path.read_text(encoding="utf-8"))
        else:
            raw_data = config_source

        config = MCPConfigFile.model_validate(raw_data)
        for name, server_def in config.mcpServers.items():
            if server_def.enabled:
                self.register_server(name, server_def)

    def register_server(
        self,
        name: str,
        config: MCPServerDefinition,
        handler: Callable[[str, dict[str, Any]], Any] | None = None,
        transport_kind: MCPTransportKind | None = None,
    ) -> None:
        """Registra um servidor resolvendo um transporte real (nunca um handler falso)."""
        with self._lock:
            self.servers[name] = config
            breaker = CircuitBreaker(
                failure_threshold=config.max_failures,
                recovery_timeout=config.reset_timeout_seconds,
            )
            self.circuit_breakers[name] = breaker

            resolved_handler = handler
            resolved_kind = transport_kind
            if resolved_handler is None:
                resolved_handler, resolved_kind = self._build_transport(name, config, breaker)

            if resolved_handler is None:
                self.handlers.pop(name, None)
                self.transport_kinds[name] = MCPTransportKind.UNAVAILABLE.value
                logger.warning(
                    "MCP server '%s' sem transporte válido (stdio command, SSE url ou in-process)",
                    name,
                )
                return

            self.handlers[name] = resolved_handler
            self.transport_kinds[name] = (resolved_kind or MCPTransportKind.IN_PROCESS).value

    def _build_transport(
        self,
        name: str,
        config: MCPServerDefinition,
        breaker: CircuitBreaker,
    ) -> tuple[Callable[[str, dict[str, Any]], Any] | None, MCPTransportKind | None]:
        """Instantiate the real transport described by the server definition."""
        if config.transport == "sse" and config.url:
            sse_client = RemoteMCPSSEClient(
                endpoint=config.url,
                auth_token=config.bearer_token,
                circuit_breaker=breaker,
            )
            self.transports[name] = sse_client
            return (lambda tool, args: sse_client.call_tool(tool, args)), MCPTransportKind.SSE

        if config.command:
            try:
                stdio_client = StdioMCPClient(
                    command=config.command,
                    args=config.args,
                    env=config.env,
                    cwd=self.workspace_root,
                    timeout=float(os.environ.get("CORP_MCP_STDIO_TIMEOUT", "30")),
                )
            except (OSError, RuntimeError, ValueError, MCPProtocolError) as exc:
                logger.warning("Falha ao iniciar transporte stdio de '%s': %s", name, exc)
                return None, None
            self.transports[name] = stdio_client
            return (lambda tool, args: stdio_client.call_tool(tool, args)), MCPTransportKind.STDIO

        return None, None

    def register_inprocess_server(self, name: str, server: Any) -> int:
        """Conecta um servidor MCP in-process (ex.: CorporateEngineerMCPServer) e seu catálogo."""
        tools_payload = server.list_tools()

        def _handler(tool: str, args: dict[str, Any]) -> MCPToolResult:
            response = server.handle_request(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "tools/call",
                    "params": {"name": tool, "arguments": args},
                }
            )
            if not isinstance(response, dict) or "result" not in response:
                raise MCPProtocolError(
                    f"Servidor in-process '{name}' não retornou resultado para '{tool}'"
                )
            result = response["result"]
            content = result.get("content") or []
            text = "\n".join(
                str(item.get("text", "")) for item in content if isinstance(item, dict)
            )
            return MCPToolResult(tool_name=tool, is_error=bool(result.get("isError")), content=text)

        self.register_server(
            name,
            MCPServerDefinition(transport="stdio", enabled=True),
            handler=_handler,
            transport_kind=MCPTransportKind.IN_PROCESS,
        )
        for raw in tools_payload:
            tool_name = str(raw.get("name", "")).strip()
            if not tool_name:
                continue
            self.register_tool(
                MCPNamespacedTool(
                    server_name=name,
                    tool_name=tool_name,
                    namespaced_name=f"{name}.{tool_name}",
                    description=str(raw.get("description", "")),
                    input_schema=raw.get("inputSchema") or raw.get("input_schema") or {},
                )
            )
        return len(tools_payload)

    def register_tool(self, tool: MCPNamespacedTool) -> None:
        """Registra uma ferramenta sob o namespace <server>.<tool>."""
        with self._lock:
            self.tools[tool.namespaced_name] = tool

    def list_tools(self, server_filter: str | None = None) -> list[MCPNamespacedTool]:
        """Lista ferramentas registradas com filtro opcional por servidor."""
        with self._lock:
            if server_filter:
                return [t for t in self.tools.values() if t.server_name == server_filter]
            return list(self.tools.values())

    def call_tool(
        self,
        namespaced_tool: str,
        arguments: dict[str, Any] | None = None,
    ) -> Any:
        """Executa a ferramenta sob isolamento de falha via Circuit Breaker individual."""
        if "." not in namespaced_tool:
            raise ValueError(
                f"Ferramenta '{namespaced_tool}' deve seguir o padrão namespaced '<server>.<tool>'"
            )

        server_name, tool_name = namespaced_tool.split(".", 1)
        with self._lock:
            if namespaced_tool not in self.tools:
                raise KeyError(f"Ferramenta '{namespaced_tool}' não registrada no hub MCP")

            if server_name not in self.servers:
                raise KeyError(f"Servidor '{server_name}' não registrado")
            if server_name not in self.handlers:
                raise MCPTransportUnavailableError(
                    f"Servidor '{server_name}' sem transporte válido (UNAVAILABLE)"
                )

            breaker = self.circuit_breakers[server_name]
            handler = self.handlers[server_name]

        args = arguments or {}

        # Execução protegida por Circuit Breaker individual
        return breaker.execute(handler, tool_name, args)

    def prune_tools_for_prompt(
        self,
        prompt: str,
        max_tools: int = 5,
        use_semantic_rerank: bool = True,
    ) -> list[MCPNamespacedTool]:
        """Utiliza Fast-Guard léxico + Sistema 1 seletivo para ranquear ferramentas MCP."""
        with self._lock:
            tools_snapshot = list(self.tools.values())

        if not tools_snapshot:
            return []

        prompt_tokens = set(re.findall(r"\b\w+\b", prompt.lower()))

        scored_tools: list[tuple[float, MCPNamespacedTool]] = []
        for tool in tools_snapshot:
            tool_text = f"{tool.server_name} {tool.tool_name} {tool.description}".lower()
            tool_tokens = set(re.findall(r"\b\w+\b", tool_text))
            matches = prompt_tokens.intersection(tool_tokens)

            # Bônus por correspondência exata de servidor
            server_bonus = 3.0 if tool.server_name.lower() in prompt_tokens else 0.0
            score = len(matches) * 2.0 + server_bonus

            scored_tools.append((score, tool))

        top_score = max(s for s, _ in scored_tools)
        if (
            use_semantic_rerank
            and self._router is not None
            and len(tools_snapshot) > 1
            and top_score == 0.0
        ):
            candidates = [t for _, t in scored_tools[:12]]
            choices = {
                t.namespaced_name: f"{t.server_name}.{t.tool_name}: {t.description or t.tool_name}"
                for t in candidates
            }
            try:
                decision = self._router.engine.decide_choice(
                    state=prompt,
                    choices=choices,
                    instructions="Selecione a ferramenta MCP mais útil para atender ao pedido.",
                )
                scored_tools = [
                    (
                        base_score + decision.probabilities.get(tool.namespaced_name, 0.0) * 10.0,
                        tool,
                    )
                    for base_score, tool in scored_tools
                ]
            except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                logger.debug("Semantic MCP tool pruning fell back to lexical scoring: %s", exc)

        # Ordena por score decrescente
        scored_tools.sort(key=lambda x: x[0], reverse=True)
        return [tool for _, tool in scored_tools[:max_tools]]

    def get_status(self) -> MCPHubStatus:
        """Retorna o status consolidado de saúde e governança de todo o pool de servidores."""
        with self._lock:
            active = list(self.servers.keys())
            states = {s: self.circuit_breakers[s].state.value for s in active}
            tools_count: dict[str, int] = {}
            for t in self.tools.values():
                tools_count[t.server_name] = tools_count.get(t.server_name, 0) + 1

            total_tools_count = len(self.tools)
            transport_kinds = dict(self.transport_kinds)
            unavailable = sorted(
                name
                for name in self.servers
                if self.transport_kinds.get(name) == MCPTransportKind.UNAVAILABLE.value
            )

        return MCPHubStatus(
            total_servers=len(active),
            active_servers=active,
            circuit_states=states,
            total_tools=total_tools_count,
            tools_by_server=tools_count,
            transport_kinds=transport_kinds,
            unavailable_servers=unavailable,
        )

    def close(self) -> None:
        """Close every transport client exactly once (idempotent)."""
        with self._lock:
            clients = list(self.transports.values())
            self.transports.clear()
        for client in clients:
            close = getattr(client, "close", None)
            if callable(close):
                try:
                    close()
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Transport close failed: %s", exc)
