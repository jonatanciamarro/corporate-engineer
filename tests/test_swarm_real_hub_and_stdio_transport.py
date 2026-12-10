"""Shift-Left TDD: Swarm real e MCP Hub conectado sem stubs (Sprint 3 / IMP-0061).

Contratos cobertos (ADR-056):
- hub resolve transporte real (stdio/SSE/in-process) e nunca registra handler falso;
- StdMCPClient JSON-RPC 2.0 sobre subprocesso, com timeout e resposta validada;
- analisadores do swarm respeitam o escopo de paths citado no prompt;
- proveniencia de execucao tipada (AGENT_EXECUTED / STATIC_PROXY / SKIPPED);
- concorrencia segura no hub.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from corporate_engineer.mcp.client import MCPProtocolError, StdioMCPClient
from corporate_engineer.mcp.hub import MCPEnterpriseHub, MCPTransportUnavailableError
from corporate_engineer.models import (
    MCPServerDefinition,
    MCPToolResult,
    SwarmExecutionKind,
    SwarmMember,
)
from corporate_engineer.orchestrator.swarm import SwarmCoordinator

_FAKE_AWS_KEY = "AKIA" + "IOSFODNN7EXAMPLE"

_FIXTURE_SERVER = """
import json
import sys

for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    request = json.loads(line)
    method = request.get("method")
    request_id = request.get("id")
    if request_id is None:
        continue
    if method == "initialize":
        result = {"protocolVersion": "2024-11-05", "capabilities": {}, "serverInfo": {"name": "fixture", "version": "0.1"}}
    elif method == "tools/list":
        result = {"tools": [{"name": "echo", "description": "echo args", "inputSchema": {"type": "object"}}]}
    elif method == "tools/call":
        arguments = (request.get("params") or {}).get("arguments") or {}
        result = {"content": [{"type": "text", "text": json.dumps(arguments)}], "isError": False}
    elif method == "ping":
        result = {}
    else:
        result = {}
    sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": request_id, "result": result}) + "\\n")
    sys.stdout.flush()
"""


def _write_fixture(tmp_path: Path) -> Path:
    fixture = tmp_path / "fixture_server.py"
    fixture.write_text(_FIXTURE_SERVER, encoding="utf-8")
    return fixture


# --- Hub: transporte real, nunca stub ----------------------------------------


def test_hub_never_registers_a_fake_handler(tmp_path: Path) -> None:
    """A server without transport must be UNAVAILABLE and call_tool must raise."""
    from corporate_engineer.models import MCPNamespacedTool

    hub = MCPEnterpriseHub(workspace_root=tmp_path)
    hub.register_server("ghost", MCPServerDefinition(transport="stdio", enabled=True))
    hub.register_tool(
        MCPNamespacedTool(server_name="ghost", tool_name="x", namespaced_name="ghost.x")
    )

    status = hub.get_status()
    assert "ghost" in status.unavailable_servers
    assert status.transport_kinds["ghost"] == "UNAVAILABLE"
    with pytest.raises(MCPTransportUnavailableError):
        hub.call_tool("ghost.x", {})


def test_hub_connects_real_stdio_transport(tmp_path: Path) -> None:
    """stdio servers get a real JSON-RPC client confined to the workspace."""
    from corporate_engineer.models import MCPNamespacedTool

    fixture = _write_fixture(tmp_path)
    hub = MCPEnterpriseHub(workspace_root=tmp_path)
    hub.register_server("echo", MCPServerDefinition(command=sys.executable, args=[str(fixture)]))
    hub.register_tool(
        MCPNamespacedTool(server_name="echo", tool_name="echo", namespaced_name="echo.echo")
    )

    result = hub.call_tool("echo.echo", {"n": 7})
    assert isinstance(result, MCPToolResult)
    assert result.is_error is False
    assert "7" in result.content
    assert hub.get_status().transport_kinds["echo"] == "STDIO"
    assert hub.transports["echo"].cwd == tmp_path.resolve()
    hub.close()


def test_hub_resolves_sse_transport(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A server with url/transport=sse is wired to RemoteMCPSSEClient."""
    from corporate_engineer.models import MCPNamespacedTool

    captured: dict[str, object] = {}

    class _StubSSE:
        def __init__(
            self,
            endpoint: str,
            auth_token: str | None = None,
            timeout: float = 10.0,
            circuit_breaker: object | None = None,
        ) -> None:
            captured.update(endpoint=endpoint, auth_token=auth_token)
            self.circuit_breaker = circuit_breaker

        def call_tool(self, tool_name: str, arguments: dict) -> MCPToolResult:
            return MCPToolResult(tool_name=tool_name, is_error=False, content=json.dumps(arguments))

    monkeypatch.setattr("corporate_engineer.mcp.hub.RemoteMCPSSEClient", _StubSSE)
    hub = MCPEnterpriseHub(workspace_root=tmp_path)
    hub.register_server(
        "remote",
        MCPServerDefinition(transport="sse", url="https://mcp.example/sse", bearer_token="tok"),
    )
    hub.register_tool(
        MCPNamespacedTool(server_name="remote", tool_name="echo", namespaced_name="remote.echo")
    )

    assert hub.get_status().transport_kinds["remote"] == "SSE"
    result = hub.call_tool("remote.echo", {"a": 1})
    assert result.is_error is False
    assert captured == {"endpoint": "https://mcp.example/sse", "auth_token": "tok"}


def test_hub_inprocess_bridge_exposes_server_catalog(tmp_path: Path) -> None:
    """The in-process bridge registers the real CorporateEngineerMCPServer catalog."""
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    hub = MCPEnterpriseHub(workspace_root=tmp_path)
    registered = hub.register_inprocess_server("corporate-engineer", server)

    assert registered >= 20
    assert hub.get_status().transport_kinds["corporate-engineer"] == "IN_PROCESS"
    result = hub.call_tool("corporate-engineer.ast_symbols", {"target_path": "."})
    assert result.is_error is False


# --- StdioMCPClient ----------------------------------------------------------


def test_stdio_client_round_trip(tmp_path: Path) -> None:
    fixture = _write_fixture(tmp_path)
    client = StdioMCPClient([sys.executable, str(fixture)], cwd=tmp_path, timeout=20)
    try:
        tools = client.list_tools()
        assert [tool["name"] for tool in tools] == ["echo"]
        result = client.call_tool("echo", {"value": 42})
        assert result.is_error is False
        assert "42" in result.content
    finally:
        client.close()

    assert client.argv[0] == sys.executable
    assert client.cwd == tmp_path.resolve()
    assert client.closed is True


def test_stdio_client_timeout_kills_child(tmp_path: Path) -> None:
    """A silent server must time out, be terminated, and raise a typed error."""
    hang = tmp_path / "hang.py"
    hang.write_text("import time\nwhile True:\n    time.sleep(0.5)\n", encoding="utf-8")

    with pytest.raises(MCPProtocolError):
        StdioMCPClient([sys.executable, str(hang)], cwd=tmp_path, timeout=0.5)


def test_stdio_client_rejects_malformed_response(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text(
        "import sys\nfor line in sys.stdin:\n    print('not json', flush=True)\n",
        encoding="utf-8",
    )

    with pytest.raises(MCPProtocolError):
        StdioMCPClient([sys.executable, str(bad)], cwd=tmp_path, timeout=5)


# --- Swarm: escopo do prompt e proveniencia ----------------------------------


def _member(role: str) -> SwarmMember:
    return SwarmMember(
        agent_id=f"{role[:4]}-01", role=role, task_prompt="", allowed_tools=[], status="IDLE"
    )


def test_swarm_analyzer_respects_prompt_scope(tmp_path: Path) -> None:
    """A secret outside the prompt scope must not be reported; inside it must."""
    dirty = tmp_path / "dirty"
    clean = tmp_path / "clean"
    dirty.mkdir()
    clean.mkdir()
    (dirty / "leak.py").write_text(f"AWS_KEY = '{_FAKE_AWS_KEY}'\n", encoding="utf-8")
    (clean / "ok.py").write_text("x = 1\n", encoding="utf-8")

    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    member = _member("security-reviewer")

    clean_output, clean_ok, clean_err = coordinator._execute_deterministic_role(
        member, f"revise {clean}", []
    )
    assert clean_ok is True, (clean_output, clean_err)
    assert "0 secret" in clean_output

    dirty_output, dirty_ok, dirty_err = coordinator._execute_deterministic_role(
        member, f"revise {dirty}", []
    )
    assert dirty_ok is False
    assert "secret" in (dirty_err or "").lower()
    assert "dirty" in dirty_output


def test_swarm_analyzer_declares_workspace_fallback(tmp_path: Path) -> None:
    """Without paths in the prompt the fallback must be explicit, never silent."""
    (tmp_path / "ok.py").write_text("x = 1\n", encoding="utf-8")
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    output, ok, _ = coordinator._execute_deterministic_role(
        _member("security-reviewer"), "revise o código", []
    )
    assert ok is True
    assert "workspace" in output.lower()
    assert "prompt sem paths" in output.lower()


def test_swarm_reports_execution_provenance(tmp_path: Path) -> None:
    """Static analyzers, agent executors and skips must be distinguishable."""
    empty_hub = MCPEnterpriseHub(workspace_root=tmp_path)
    coordinator = SwarmCoordinator(hub=empty_hub, workspace_path=tmp_path)

    report = coordinator.run_fan_out(
        "auditoria",
        [
            {"role": "architect", "task": f"audite {tmp_path}"},
            {"role": "tdd-guide", "task": "escreva testes"},
        ],
    )
    kinds = {result.role: result.execution_kind for result in report.results}
    assert kinds["architect"] == SwarmExecutionKind.STATIC_PROXY
    assert kinds["tdd-guide"] == SwarmExecutionKind.SKIPPED
    assert report.static_proxy_tasks == 1
    assert report.agent_executed_tasks == 0
    assert "SKIPPED" in report.aggregated_consensus or "REJECTED" in report.aggregated_consensus


def test_swarm_marks_agent_executor_results(tmp_path: Path) -> None:
    """A pluggable role executor is AGENT_EXECUTED, not a static proxy."""
    empty_hub = MCPEnterpriseHub(workspace_root=tmp_path)
    coordinator = SwarmCoordinator(
        hub=empty_hub,
        workspace_path=tmp_path,
        role_executor=lambda member, prompt, tools: f"agente executou {member.role}",
    )
    report = coordinator.run_fan_out("x", [{"role": "tdd-guide", "task": "t"}])

    assert report.results[0].execution_kind == SwarmExecutionKind.AGENT_EXECUTED
    assert report.agent_executed_tasks == 1


# --- Contratos e concorrencia ------------------------------------------------


def test_new_dto_defaults_are_backward_compatible() -> None:
    from corporate_engineer.models import MCPHubStatus, SwarmGoalReport, SwarmTaskResult

    assert MCPHubStatus().transport_kinds == {}
    assert MCPHubStatus().unavailable_servers == []
    task = SwarmTaskResult(agent_id="a", role="r", output="o", success=True)
    assert task.execution_kind == SwarmExecutionKind.STATIC_PROXY
    assert SwarmGoalReport(goal="g", swarm_name="s").agent_executed_tasks == 0


def test_hub_concurrent_calls_are_thread_safe(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer
    from corporate_engineer.models import MCPNamespacedTool

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    hub = MCPEnterpriseHub(workspace_root=tmp_path)
    hub.register_inprocess_server("corporate-engineer", server)
    hub.register_tool(
        MCPNamespacedTool(
            server_name="corporate-engineer",
            tool_name="ast_symbols",
            namespaced_name="corporate-engineer.ast_symbols",
        )
    )

    def _call(_: int) -> bool:
        return (
            hub.call_tool("corporate-engineer.ast_symbols", {"target_path": "."}).is_error is False
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_call, range(8)))
    assert all(results)
