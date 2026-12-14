"""Shift-Left TDD for IMP-0082 / ADR-067 Onda 2: cobertura de eventos e contrato.

Escopo honesto da Onda 2 (sem inventar hooks novos):

- repasse dos campos comuns de entrada (session_id, permission_mode,
  tool_use_id, agent_id/agent_type, source no SessionStart,
  last_assistant_message no Stop) para o payload normalizado;
- PermissionRequest -> pre_tool_security_guard: um deny do guard vira
  `hookSpecificOutput.decision.behavior="deny"`; allow do guard NAO
  auto-aprova (o prompt normal do usuario continua);
- PostToolUseFailure -> post_tool_auto_healer entregue como contexto;
- PreToolUse: `ask` explicito do hook e `additionalContext` sao repassados;
  `allow` do guard continua NAO sendo repassado (nao pular o prompt de permissao);
- os arquivos .claude/settings.json e .codex/hooks.json declaram os novos eventos.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
ADAPTER_PATH = WORKSPACE_ROOT / ".agents" / "orchestration" / "hooks" / "harness_hook.py"
CLAUDE_SETTINGS_PATH = WORKSPACE_ROOT / ".claude" / "settings.json"
CODEX_HOOKS_PATH = WORKSPACE_ROOT / ".codex" / "hooks.json"


def _load_adapter() -> ModuleType:
    spec = importlib.util.spec_from_file_location("harness_hook_wave2", ADAPTER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _settings() -> dict[str, Any]:
    return json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))


# --- Repasse de campos de entrada ---------------------------------------------------


def test_normalize_forwards_common_fields() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "session_id": "abc123",
            "permission_mode": "acceptEdits",
            "tool_use_id": "toolu_01",
            "agent_id": "agent-7",
            "agent_type": "security-reviewer",
            "tool_name": "Write",
            "tool_input": {"file_path": "src/x.py", "content": "x = 1"},
        }
    )
    assert normalized["session_id"] == "abc123"
    assert normalized["permission_mode"] == "acceptEdits"
    assert normalized["tool_use_id"] == "toolu_01"
    assert normalized["agent_id"] == "agent-7"
    assert normalized["agent_type"] == "security-reviewer"


def test_normalize_forwards_session_start_source_and_stop_message() -> None:
    adapter = _load_adapter()
    start = adapter.normalize_payload({"hook_event_name": "SessionStart", "source": "resume"})
    assert start["source"] == "resume"
    stop = adapter.normalize_payload(
        {"hook_event_name": "Stop", "last_assistant_message": "resumo do turno"}
    )
    assert stop["last_assistant_message"] == "resumo do turno"


# --- PermissionRequest ---------------------------------------------------------------


def test_permission_request_denies_when_guard_denies(monkeypatch: Any) -> None:
    adapter = _load_adapter()
    monkeypatch.setattr(
        adapter,
        "run_pipeline_hook",
        lambda *a, **k: {"decision": "deny", "reason": "segredo exposto"},
    )
    raw = adapter.build_output(
        {"hook_event_name": "PermissionRequest", "tool_name": "Write", "tool_input": {}},
        "pre_tool_security_guard",
    )
    assert raw is not None
    parsed = json.loads(raw)
    output = parsed["hookSpecificOutput"]
    assert output["hookEventName"] == "PermissionRequest"
    assert output["decision"]["behavior"] == "deny"
    assert "segredo exposto" in output["decision"].get("message", "")


def test_permission_request_does_not_auto_approve_on_guard_allow(monkeypatch: Any) -> None:
    adapter = _load_adapter()
    monkeypatch.setattr(adapter, "run_pipeline_hook", lambda *a, **k: {"decision": "allow"})
    raw = adapter.build_output(
        {"hook_event_name": "PermissionRequest", "tool_name": "Bash", "tool_input": {}},
        "pre_tool_security_guard",
    )
    assert raw is None


# --- PostToolUseFailure / PreToolUse enriquecido -----------------------------------


def test_post_tool_use_failure_delivers_context() -> None:
    adapter = _load_adapter()
    raw = adapter.format_output(
        "PostToolUseFailure",
        {"injectSteps": [{"systemMessage": {"systemMessage": "falha analisada"}}]},
    )
    assert raw is not None
    parsed = json.loads(raw)
    assert parsed["hookSpecificOutput"]["hookEventName"] == "PostToolUseFailure"
    assert parsed["hookSpecificOutput"]["additionalContext"] == "falha analisada"


def test_pre_tool_use_forwards_explicit_ask(monkeypatch: Any) -> None:
    adapter = _load_adapter()
    raw = adapter.format_output("PreToolUse", {"permissionDecision": "ask", "reason": "confirme"})
    assert raw is not None
    output = json.loads(raw)["hookSpecificOutput"]
    assert output["permissionDecision"] == "ask"
    assert output["permissionDecisionReason"] == "confirme"


def test_pre_tool_use_keeps_not_forwarding_allow() -> None:
    adapter = _load_adapter()
    assert adapter.format_output("PreToolUse", {"decision": "allow"}) is None


def test_pre_tool_use_denial_carries_additional_context(monkeypatch: Any) -> None:
    adapter = _load_adapter()
    raw = adapter.format_output(
        "PreToolUse",
        {
            "decision": "deny",
            "reason": "bloqueado",
            "injectSteps": [{"systemMessage": {"systemMessage": "dica de correção"}}],
        },
    )
    assert raw is not None
    output = json.loads(raw)["hookSpecificOutput"]
    assert output["permissionDecision"] == "deny"
    assert output["additionalContext"] == "dica de correção"


# --- Wiring dos novos eventos --------------------------------------------------------


def test_claude_settings_declare_wave2_events() -> None:
    hooks = _settings()["hooks"]
    assert "PermissionRequest" in hooks
    assert "PostToolUseFailure" in hooks
    for group in hooks["PermissionRequest"]:
        for handler in group["hooks"]:
            assert handler.get("onFailure") == "block"


def test_codex_hooks_declare_post_tool_use_failure() -> None:
    hooks = json.loads(CODEX_HOOKS_PATH.read_text(encoding="utf-8"))["hooks"]
    assert "PostToolUseFailure" in hooks
