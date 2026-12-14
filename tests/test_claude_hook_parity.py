"""Shift-Left TDD for IMP-0082 / ADR-067: paridade dos hooks Claude Code (Onda 1).

Gaps provados na engenharia reversa (docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md):

- lancador: `python` nu pode nao existir no PATH -> hook nao inicia;
  usar `${CLAUDE_PROJECT_DIR}` e a cadeia da `.venv` com fallback;
- `onFailure: "block"` nos handlers de `PreToolUse`: timeout/crash do guard
  nao pode liberar a tool (Claude trata falha como nao-bloqueante por padrao);
- matcher cobre `NotebookEdit` e tools MCP (`mcp__*`), que passavam sem guard;
- ordenacao de timeouts: harness > adapter > filho (`CORP_HOOK_TIMEOUT_SECONDS`);
- `stop_hook_active` e repassado ao gate do Stop (sem re-bloqueio) e o
  feedback nao-bloqueante usa `hookSpecificOutput.additionalContext`.
"""

from __future__ import annotations

import importlib.util
import json
from collections.abc import Iterator
from pathlib import Path
from types import ModuleType
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
ADAPTER_PATH = WORKSPACE_ROOT / ".agents" / "orchestration" / "hooks" / "harness_hook.py"
CLAUDE_SETTINGS_PATH = WORKSPACE_ROOT / ".claude" / "settings.json"
CODEX_HOOKS_PATH = WORKSPACE_ROOT / ".codex" / "hooks.json"


def _load_adapter() -> ModuleType:
    spec = importlib.util.spec_from_file_location("harness_hook_parity", ADAPTER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _settings() -> dict[str, Any]:
    assert CLAUDE_SETTINGS_PATH.is_file()
    return json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))


def _handlers(node: Any) -> Iterator[dict[str, Any]]:
    if isinstance(node, dict):
        if node.get("type") == "command":
            yield node
        for child in node.values():
            yield from _handlers(child)
    elif isinstance(node, list):
        for child in node:
            yield from _handlers(child)


def _commands(data: dict[str, Any]) -> list[str]:
    return [str(handler.get("command", "")) for handler in _handlers(data)]


def test_pre_tool_use_command_hooks_fail_closed() -> None:
    data = _settings()
    groups = data["hooks"]["PreToolUse"]
    assert groups
    for group in groups:
        for handler in group["hooks"]:
            assert handler.get("onFailure") == "block", handler


def test_matcher_covers_mcp_tools_and_notebook_edit() -> None:
    data = _settings()
    pre_matchers = " ".join(str(g.get("matcher", "")) for g in data["hooks"]["PreToolUse"])
    post_matchers = " ".join(str(g.get("matcher", "")) for g in data["hooks"]["PostToolUse"])
    for needle in ("Write", "Edit", "MultiEdit", "NotebookEdit", "Bash", "mcp__"):
        assert needle in pre_matchers, f"PreToolUse matcher sem {needle}: {pre_matchers}"
    for needle in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        assert needle in post_matchers, f"PostToolUse matcher sem {needle}: {post_matchers}"


def test_commands_pin_project_dir_and_venv_chain() -> None:
    for command in _commands(_settings()):
        assert "${CLAUDE_PROJECT_DIR}" in command, command
        assert ".venv/Scripts/python.exe" in command, command
        assert ".venv/bin/python" in command, command
        assert "|| py " in command, command
        assert "|| python " in command, command


def test_timeout_ordering_outer_gt_adapter_gt_child() -> None:
    adapter = _load_adapter()
    timeouts = [int(handler.get("timeout", 600)) for handler in _handlers(_settings())]
    outer = min(timeouts)

    assert outer >= 60
    assert adapter.HARNESS_HOOK_TIMEOUT_SECONDS == 45.0
    assert adapter.CHILD_HOOK_TIMEOUT_SECONDS == 30.0
    assert outer > adapter.HARNESS_HOOK_TIMEOUT_SECONDS > adapter.CHILD_HOOK_TIMEOUT_SECONDS
    assert adapter._child_env()["CORP_HOOK_TIMEOUT_SECONDS"] == "30"


def test_normalize_forwards_stop_hook_active() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload({"hook_event_name": "Stop", "stop_hook_active": True})
    assert normalized["stop_hook_active"] is True
    assert adapter.normalize_payload({"hook_event_name": "Stop"})["stop_hook_active"] is False


def test_build_output_forwards_stop_hook_active_to_gate(monkeypatch: Any) -> None:
    adapter = _load_adapter()
    captured: dict[str, Any] = {}

    def fake_run(hook_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        captured.update(payload)
        return {}

    monkeypatch.setattr(adapter, "run_pipeline_hook", fake_run)
    adapter.build_output(
        {"hook_event_name": "Stop", "stop_hook_active": True}, "session_turnover_gate"
    )
    assert captured["stop_hook_active"] is True


def test_stop_non_block_feedback_uses_additional_context() -> None:
    adapter = _load_adapter()
    raw = adapter.format_output(
        "Stop", {"injectSteps": [{"systemMessage": {"systemMessage": "aviso"}}]}
    )
    assert raw is not None
    parsed = json.loads(raw)
    assert "decision" not in parsed
    assert parsed["hookSpecificOutput"] == {
        "hookEventName": "Stop",
        "additionalContext": "aviso",
    }


def test_normalize_notebook_edit_payload() -> None:
    adapter = _load_adapter()
    normalized = adapter.normalize_payload(
        {
            "hook_event_name": "PreToolUse",
            "tool_name": "NotebookEdit",
            "tool_input": {
                "notebook_path": "notebooks/a.ipynb",
                "new_source": "print(1)",
                "edit_mode": "replace",
            },
        }
    )
    args = normalized["toolCall"]["args"]
    assert normalized["toolCall"]["name"] == "edit_file"
    assert args["Path"] == "notebooks/a.ipynb"
    assert args["Content"] == "print(1)"


def test_codex_hooks_use_venv_chain() -> None:
    commands = _commands(json.loads(CODEX_HOOKS_PATH.read_text(encoding="utf-8")))
    assert commands
    for command in commands:
        assert ".venv/Scripts/python.exe" in command, command
        assert "|| python " in command, command
