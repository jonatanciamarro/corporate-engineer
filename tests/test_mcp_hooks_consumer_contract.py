"""Consumer/provider contract tests for MCP tools + hooks (IMP-0126 / ADR-070).

Bidirectional and fail-closed: manifest absence or drift = FAIL.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from corporate_engineer.mcp.server import CorporateEngineerMCPServer

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "tests" / "contracts" / "mcp_consumer_contract.json"
HOOKS = ROOT / ".agents" / "hooks.json"
_HANDLER_RE = re.compile(r"run_hook\.py\s+([a-z_]+)")


def _load_manifest() -> dict:
    assert MANIFEST.is_file(), f"manifesto ausente (fail-closed): {MANIFEST}"
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _handler_name(command: str) -> str:
    match = _HANDLER_RE.search(command)
    assert match, f"handler run_hook.py não encontrado no comando: {command!r}"
    return match.group(1)


def _normalize_hooks(raw: dict) -> dict[str, list[dict]]:
    root = raw.get("corp-pipeline-orchestrator")
    assert isinstance(root, dict), "hooks.json sem raiz corp-pipeline-orchestrator"
    events = ["SessionStart", "PreInvocation", "PreToolUse", "PostToolUse", "Stop"]
    out: dict[str, list[dict]] = {}
    for event in events:
        entries = root.get(event, [])
        assert isinstance(entries, list), f"evento {event} inválido"
        normalized = []
        for entry in entries:
            if "hooks" in entry:
                for hook in entry["hooks"]:
                    item = {
                        "type": hook.get("type"),
                        "timeout": hook.get("timeout"),
                        "handler": _handler_name(str(hook.get("command", ""))),
                    }
                    if "matcher" in entry:
                        item["matcher"] = entry["matcher"]
                    normalized.append(item)
            else:
                item = {
                    "type": entry.get("type"),
                    "timeout": entry.get("timeout"),
                    "handler": _handler_name(str(entry.get("command", ""))),
                }
                if "matcher" in entry:
                    item["matcher"] = entry["matcher"]
                normalized.append(item)
        out[event] = normalized
    return out


def test_mcp_tool_contract_matches_manifest_bidirectionally() -> None:
    manifest = _load_manifest()
    expected = manifest["tools"]
    assert manifest["meta"]["tools_count"] == 27

    server = CorporateEngineerMCPServer(workspace_root=ROOT)
    actual = {tool["name"]: tool for tool in server.list_tools()}

    assert set(actual) == set(expected), (
        f"drift de tools: only_actual={sorted(set(actual) - set(expected))} "
        f"only_expected={sorted(set(expected) - set(actual))}"
    )
    for name, spec in expected.items():
        tool = actual[name]
        assert tool.get("description"), name
        schema = tool.get("inputSchema", {})
        assert schema.get("type") == "object", name
        required = sorted(schema.get("required", []))
        assert required == sorted(spec.get("required", [])), name
        props = schema.get("properties", {})
        for prop, p_spec in spec.get("properties", {}).items():
            assert prop in props, f"{name}.{prop} ausente"
            if "type" in p_spec:
                assert props[prop].get("type") == p_spec["type"], f"{name}.{prop}.type"


def test_mcp_manifest_declares_known_mutating_and_gated_tools() -> None:
    manifest = _load_manifest()
    tools = manifest["tools"]
    assert "fix_auto" in manifest["meta"].get("mutating_tools_gated", [])
    assert "fix_auto" not in tools  # gated by default (allow_mutations=False)
    for name in ("blast_radius", "eval_scorecard", "audit_wiring", "secret_scan", "sysinit_probe"):
        assert tools[name]["mutating"] is False


def test_hooks_contract_matches_manifest_bidirectionally() -> None:
    manifest = _load_manifest()
    expected = manifest["hooks"]
    assert manifest["meta"]["hooks_count"] == 5
    assert HOOKS.is_file(), ".agents/hooks.json ausente"

    actual = _normalize_hooks(json.loads(HOOKS.read_text(encoding="utf-8")))
    assert set(actual) == set(expected)

    for event, expected_entries in expected.items():
        actual_entries = actual[event]

        # compare as sorted lists of dicts by stable key
        def key(e: dict) -> str:
            return json.dumps(e, sort_keys=True)

        assert sorted(actual_entries, key=key) == sorted(expected_entries, key=key), event
