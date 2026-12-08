"""Shift-Left TDD: adaptadores de harness Claude Code e Codex (Invariante 9).

O Corp-Pipeline nasceu no contrato Antigravity (`toolCall.name/args` + protojson
`injectSteps`). Claude Code e Codex usam `tool_name`/`tool_input`/`prompt` e
`hookSpecificOutput`. Estes testes travam a traducao nos dois sentidos e garantem
que os arquivos de configuracao despacham os 5 hooks de ciclo de vida e o MCP.
"""

from __future__ import annotations

import importlib.util
import json
import tomllib
from pathlib import Path
from types import ModuleType
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
ADAPTER_PATH = WORKSPACE_ROOT / ".agents" / "orchestration" / "hooks" / "harness_hook.py"
CLAUDE_SETTINGS_PATH = WORKSPACE_ROOT / ".claude" / "settings.json"
CODEX_HOOKS_PATH = WORKSPACE_ROOT / ".codex" / "hooks.json"
CODEX_CONFIG_PATH = WORKSPACE_ROOT / ".codex" / "config.toml"
CLAUDE_MCP_PATH = WORKSPACE_ROOT / ".mcp.json"

EXPECTED_HOOKS = {
    "session_start",
    "proactive_advisor",
    "pre_tool_security_guard",
    "post_tool_auto_healer",
    "session_turnover_gate",
}


def _load_adapter() -> ModuleType:
    assert ADAPTER_PATH.is_file(), f"Adaptador universal ausente: {ADAPTER_PATH}"
    spec = importlib.util.spec_from_file_location("harness_hook", ADAPTER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _collect_hook_names(node: Any) -> set[str]:
    names: set[str] = set()
    if isinstance(node, dict):
        command = node.get("command")
        if isinstance(command, str):
            names.update(part for part in command.split() if part in EXPECTED_HOOKS)
        for child in node.values():
            names.update(_collect_hook_names(child))
    elif isinstance(node, list):
        for child in node:
            names.update(_collect_hook_names(child))
    return names


# --- Normalizacao de entrada (harness -> contrato do Corp-Pipeline) -----------


def test_normalize_claude_write_payload() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "cwd": str(WORKSPACE_ROOT),
            "tool_name": "Write",
            "tool_input": {"file_path": "src/x.py", "content": "TOKEN = 'x'"},
        }
    )
    assert normalized["toolCall"]["name"] == "write_file"
    assert normalized["toolCall"]["args"]["Path"] == "src/x.py"
    assert normalized["toolCall"]["args"]["Content"] == "TOKEN = 'x'"
    assert normalized["workspacePaths"] == [str(WORKSPACE_ROOT)]


def test_normalize_claude_edit_payload() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Edit",
            "tool_input": {
                "file_path": "src/y.py",
                "old_string": "a",
                "new_string": "b",
            },
        }
    )
    assert normalized["toolCall"]["name"] == "edit_file"
    assert normalized["toolCall"]["args"]["Path"] == "src/y.py"
    assert normalized["toolCall"]["args"]["Replacement"] == "b"


def test_normalize_codex_apply_patch_payload_extracts_path() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "apply_patch",
            "tool_input": {
                "command": "*** Begin Patch\n*** Update File: src/z.py\n@@\n-a\n+b\n*** End Patch"
            },
        }
    )
    assert normalized["toolCall"]["name"] == "edit_file"
    assert normalized["toolCall"]["args"]["Path"] == "src/z.py"
    assert "src/z.py" in normalized["toolCall"]["args"]["CommandLine"]


def test_normalize_bash_payload() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "Bash",
            "tool_input": {"command": "rm -rf /"},
        }
    )
    assert normalized["toolCall"]["name"] == "bash"
    assert normalized["toolCall"]["args"]["CommandLine"] == "rm -rf /"


def test_normalize_multiedit_payload_concatenates_all_edits() -> None:
    """MultiEdit carries edits[]; all replacement texts must reach the guard."""
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "MultiEdit",
            "tool_input": {
                "file_path": "src/x.py",
                "edits": [
                    {"old_string": "a", "new_string": "TOKEN_A"},
                    {"old_string": "b", "new_string": "TOKEN_B"},
                ],
            },
        }
    )
    args = normalized["toolCall"]["args"]
    assert args["Path"] == "src/x.py"
    assert "TOKEN_A" in args["Content"] and "TOKEN_B" in args["Content"]
    assert "TOKEN_A" in args["Replacement"] and "TOKEN_B" in args["Replacement"]


def test_pre_tool_use_fails_closed_when_hook_errors(monkeypatch) -> None:
    """A crashing/timing-out hook must deny by default, not silently allow."""
    adapter = _load_adapter()
    monkeypatch.delenv("CORP_HOOK_FAIL_OPEN", raising=False)
    monkeypatch.setattr(adapter, "run_pipeline_hook", lambda *a, **k: None)

    raw = adapter.build_output(
        {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {}},
        "pre_tool_security_guard",
    )
    assert raw is not None
    assert json.loads(raw)["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_pre_tool_use_fail_open_escape_hatch(monkeypatch) -> None:
    """CORP_HOOK_FAIL_OPEN=1 restores the legacy fail-open behaviour."""
    adapter = _load_adapter()
    monkeypatch.setenv("CORP_HOOK_FAIL_OPEN", "1")
    monkeypatch.setattr(adapter, "run_pipeline_hook", lambda *a, **k: None)

    raw = adapter.build_output(
        {"hook_event_name": "PreToolUse", "tool_name": "Write", "tool_input": {}},
        "pre_tool_security_guard",
    )
    assert raw is None


def test_normalize_prompt_payload() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {"hook_event_name": "UserPromptSubmit", "prompt": "implemente X"}
    )
    assert normalized["text"] == "implemente X"
    assert normalized["lastUserInput"] == "implemente X"
    assert normalized["invocationNum"] == 1


# --- Traducao de saida (Corp-Pipeline -> harness) -----------------------------


def test_extract_messages_from_inject_steps() -> None:
    adapter = _load_adapter()
    result = {
        "injectSteps": [
            {"systemMessage": {"systemMessage": "A"}},
            {"systemMessage": {"systemMessage": "B"}},
        ]
    }
    assert adapter.extract_messages(result) == "A\nB"
    assert adapter.extract_messages({}) == ""
    assert adapter.extract_messages(None) == ""


def test_format_context_output_for_session_and_prompt_events() -> None:
    adapter = _load_adapter()
    hook_result = {"injectSteps": [{"systemMessage": {"systemMessage": "ctx"}}]}

    for event in ("SessionStart", "UserPromptSubmit"):
        raw = adapter.format_output(event, hook_result)
        assert raw is not None
        parsed = json.loads(raw)
        assert parsed["hookSpecificOutput"]["hookEventName"] == event
        assert parsed["hookSpecificOutput"]["additionalContext"] == "ctx"

    assert adapter.format_output("UserPromptSubmit", {}) is None


def test_format_pre_tool_use_denial() -> None:
    adapter = _load_adapter()
    raw = adapter.format_output("PreToolUse", {"decision": "deny", "reason": "segredo exposto"})
    assert raw is not None
    parsed = json.loads(raw)
    output = parsed["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    assert output["permissionDecisionReason"] == "segredo exposto"

    assert adapter.format_output("PreToolUse", {"decision": "allow"}) is None


def test_format_post_tool_use_context() -> None:
    adapter = _load_adapter()
    raw = adapter.format_output(
        "PostToolUse",
        {"injectSteps": [{"systemMessage": {"systemMessage": "curou AST"}}]},
    )
    assert raw is not None
    parsed = json.loads(raw)
    assert parsed["hookSpecificOutput"]["additionalContext"] == "curou AST"


# --- Wiring dos arquivos de configuracao --------------------------------------


def test_claude_settings_dispatch_all_hooks() -> None:
    assert CLAUDE_SETTINGS_PATH.is_file(), "Falta .claude/settings.json"
    data = json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))
    assert _collect_hook_names(data) == EXPECTED_HOOKS


def test_codex_hooks_dispatch_all_hooks() -> None:
    assert CODEX_HOOKS_PATH.is_file(), "Falta .codex/hooks.json"
    data = json.loads(CODEX_HOOKS_PATH.read_text(encoding="utf-8"))
    assert _collect_hook_names(data) == EXPECTED_HOOKS


def test_mcp_server_configured_for_claude_and_codex() -> None:
    claude_mcp = json.loads(CLAUDE_MCP_PATH.read_text(encoding="utf-8"))
    claude_server = claude_mcp["mcpServers"]["corporate-engineer"]
    assert "launch_mcp.py" in " ".join(claude_server["args"])

    codex_config = tomllib.loads(CODEX_CONFIG_PATH.read_text(encoding="utf-8"))
    codex_server = codex_config["mcp_servers"]["corporate-engineer"]
    assert "launch_mcp.py" in " ".join(codex_server["args"])


def test_pipeline_command_adapters_reference_the_graph() -> None:
    """Every harness must expose a /pipeline entry that runs the real FSM."""
    adapters = [
        WORKSPACE_ROOT / ".agents" / "workflows" / "pipeline.md",
        WORKSPACE_ROOT / ".opencode" / "commands" / "pipeline.md",
        WORKSPACE_ROOT / ".claude" / "commands" / "pipeline.md",
    ]
    for path in adapters:
        assert path.is_file(), f"Adaptador /pipeline ausente: {path}"
        text = path.read_text(encoding="utf-8")
        assert "corporate_engineer.cli run" in text, (
            f"{path} nao executa o grafo real (AutonomousEngineeringGraph)"
        )
        assert "--interactive-gates" in text, f"{path} nao permite aprovar os Gates 1/2"


def test_codex_pipeline_skill_points_to_the_shared_workflow() -> None:
    """Codex has no slash-command files; its $corp-pipeline skill must point to the workflow."""
    skill_path = WORKSPACE_ROOT / ".agents" / "skills" / "corp-pipeline" / "SKILL.md"
    assert skill_path.is_file()
    text = skill_path.read_text(encoding="utf-8")
    assert ".agents/workflows/pipeline.md" in text


# --- Stop hook acionavel ------------------------------------------------------


def _load_turnover_gate() -> ModuleType:
    path = WORKSPACE_ROOT / ".agents" / "orchestration" / "hooks" / "session_turnover_gate.py"
    spec = importlib.util.spec_from_file_location("session_turnover_gate", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _verdict(**overrides: Any) -> dict[str, Any]:
    gate = _load_turnover_gate()
    kwargs: dict[str, Any] = {
        "quality_failures": [],
        "dirty_count": 0,
        "state_branch": "main",
        "active_branch": "main",
        "unpushed_count": 0,
        "stop_hook_active": False,
    }
    kwargs.update(overrides)
    return gate.build_turnover_verdict(**kwargs)


def test_stop_hook_blocks_on_quality_failure() -> None:
    verdict = _verdict(quality_failures=["secret_scan reprovado (1 achado(s))"])
    assert verdict["decision"] == "block"
    assert "secret_scan" in verdict["reason"]


def test_stop_hook_does_not_block_twice() -> None:
    verdict = _verdict(quality_failures=["wiring reprovado"], stop_hook_active=True)
    assert "decision" not in verdict
    message = verdict["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "wiring reprovado" in message


def test_stop_hook_warns_on_state_drift_and_unpushed() -> None:
    verdict = _verdict(
        dirty_count=2,
        state_branch="main",
        active_branch="feat/x",
        unpushed_count=3,
    )
    assert "decision" not in verdict
    message = verdict["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert "feat/x" in message
    assert "2 arquivo" in message
    assert "3 commit" in message


def test_stop_hook_is_quiet_when_everything_is_clean() -> None:
    assert _verdict() == {}


def test_format_stop_propagates_block_decision() -> None:
    adapter = _load_adapter()
    raw = adapter.format_output("Stop", {"decision": "block", "reason": "quality failed"})
    assert raw is not None
    parsed = json.loads(raw)
    assert parsed["decision"] == "block"
    assert parsed["reason"] == "quality failed"
