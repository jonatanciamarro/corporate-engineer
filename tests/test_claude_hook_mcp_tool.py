"""Shift-Left TDD for IMP-0082 follow-up: mcp_tool handler parity.

O Claude Code aceita handlers `mcp_tool`: chama uma tool de um servidor MCP
configurado e le o resultado como JSON de hook. Esta suíte fixa:

- a MCP tool `hook_quality_gate` do nosso servidor devolve JSON de hook valido:
  `{}` quando o fast gate passa (sem decisão) e `{"decision": "block",
  "reason": ...}` quando falha -- o Stop entao mantem o agente trabalhando;
- a tool e read-only e aparece no catalogo;
- `.claude/settings.json` declara o handler `mcp_tool` no Stop apontando para o
  nosso servidor (`corporate-engineer` / `hook_quality_gate`).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
CLAUDE_SETTINGS_PATH = WORKSPACE_ROOT / ".claude" / "settings.json"


def _call_tool(server: Any, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    response = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert response is not None
    payload = response["result"]
    assert payload["isError"] is False, payload
    data = json.loads(payload["content"][0]["text"])
    assert isinstance(data, dict)
    return data


def test_hook_quality_gate_is_registered_read_only() -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS

    specs = {spec.name: spec for spec in TOOL_SPECS}
    assert "hook_quality_gate" in specs
    assert specs["hook_quality_gate"].mutating is False
    server = CorporateEngineerMCPServer(workspace_root=WORKSPACE_ROOT, allow_mutations=False)
    assert "hook_quality_gate" in {tool["name"] for tool in server.list_tools()}


def test_hook_quality_gate_returns_empty_object_when_gate_passes(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    (tmp_path / "safe.py").write_text("x = 1\n", encoding="utf-8")
    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)

    data = _call_tool(server, "hook_quality_gate", {"include_wiring": False})

    assert data == {}


def test_hook_quality_gate_blocks_stop_when_gate_fails(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    (tmp_path / "leaky.py").write_text("KEY = 'sk-" + "A" * 40 + "'\n", encoding="utf-8")
    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)

    data = _call_tool(server, "hook_quality_gate", {"include_wiring": False})

    assert data.get("decision") == "block"
    assert "secret_scan" in data.get("reason", "")


def test_claude_stop_declares_mcp_tool_handler() -> None:
    hooks = json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))["hooks"]
    handlers = [
        handler
        for group in hooks["Stop"]
        for handler in group["hooks"]
        if handler.get("type") == "mcp_tool"
    ]
    assert handlers, "Stop sem handler mcp_tool"
    assert handlers[0]["server"] == "corporate-engineer"
    assert handlers[0]["tool"] == "hook_quality_gate"
