"""Shift-Left TDD for IMP-0082 / ADR-067 Onda 3: recursos de handler.

Escopo entregue nesta onda (Gate 1/2 aprovados pelo usuario em 2026-12-14):

- `async: true` nos handlers pos-execucao (`PostToolUse`/`PostToolUseFailure`)
  do Claude Code: o healer nao bloqueia mais o turno;
- `Notification` com `terminalSequence` (BEL) emitido localmente pelo
  adapter, sem despachar hook do pipeline (Nenhum script novo, nenhum
  modulo novo -- nada muda no reachability);
- os itens que exigem hook/MCP tool novos (`SessionEnd`, `PreCompact`,
  `SubagentStart/Stop`, `TaskCreated/Completed`, `mcp_tool`, `http`,
  empacotamento em plugin e locais de config) ficam documentados no
  `ADR-067 §5` como follow-up.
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


def _load_adapter() -> ModuleType:
    spec = importlib.util.spec_from_file_location("harness_hook_wave3", ADAPTER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _settings() -> dict[str, Any]:
    return json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))


def test_post_execution_hooks_run_async() -> None:
    hooks = _settings()["hooks"]
    for event in ("PostToolUse", "PostToolUseFailure"):
        groups = hooks[event]
        assert groups, f"{event} ausente"
        for group in groups:
            for handler in group["hooks"]:
                assert handler.get("async") is True, (event, handler)


def test_notification_event_declared() -> None:
    hooks = _settings()["hooks"]
    assert "Notification" in hooks
    commands = [
        handler["command"]
        for group in hooks["Notification"]
        for handler in group["hooks"]
        if handler.get("type") == "command"
    ]
    assert commands and "harness_hook.py" in commands[0]


def test_notification_returns_terminal_sequence_without_dispatch(monkeypatch: Any) -> None:
    adapter = _load_adapter()

    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("Notification must not dispatch a pipeline hook")

    monkeypatch.setattr(adapter, "run_pipeline_hook", _boom)

    raw = adapter.build_output({"hook_event_name": "Notification"}, "notification")

    assert raw is not None
    parsed = json.loads(raw)
    assert parsed == {"terminalSequence": "\u0007"}


def test_notification_format_uses_allowlisted_bel() -> None:
    adapter = _load_adapter()
    raw = adapter.format_output("Notification", {})
    assert raw is not None
    assert json.loads(raw)["terminalSequence"] == "\u0007"


def test_other_events_still_dispatch_normally(monkeypatch: Any) -> None:
    adapter = _load_adapter()
    calls: list[str] = []

    def _record(hook_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        calls.append(hook_name)
        return {}

    monkeypatch.setattr(adapter, "run_pipeline_hook", _record)
    adapter.build_output({"hook_event_name": "SessionStart", "source": "startup"}, "session_start")
    assert calls == ["session_start"]
