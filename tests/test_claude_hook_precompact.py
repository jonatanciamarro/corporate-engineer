"""Shift-Left TDD for IMP-0082 follow-up: PreCompact preserves project context.

Na compactação de contexto, o Claude Code usa o stdout em texto puro do hook
`PreCompact` como instruções para o resumo. O adapter injeta um lembrete
mínimo com a branch ativa do `state.md`, para que o resumo preservado não
perca o estado do pipeline. É tratado localmente (sem despachar hook do
pipeline) e nunca levanta exceção.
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
    spec = importlib.util.spec_from_file_location("harness_hook_precompact", ADAPTER_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_pre_compact_outputs_plain_text_instructions_with_state_branch(
    monkeypatch: Any, tmp_path: Path
) -> None:
    adapter = _load_adapter()
    (tmp_path / "state.md").write_text(
        "# Estado\n| **Branch Ativa** | `feat/ctx-marker-123` | nota |\n", encoding="utf-8"
    )
    monkeypatch.setattr(adapter, "_workspace_root", lambda: tmp_path)

    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("PreCompact must not dispatch a pipeline hook")

    monkeypatch.setattr(adapter, "run_pipeline_hook", _boom)

    raw = adapter.build_output({"hook_event_name": "PreCompact"}, "pre_compact_context")

    assert raw is not None
    assert not raw.lstrip().startswith("{"), "PreCompact uses plain-text stdout"
    assert "state.md" in raw
    assert "feat/ctx-marker-123" in raw
    assert len(raw) <= 1000


def test_pre_compact_survives_missing_state(monkeypatch: Any, tmp_path: Path) -> None:
    adapter = _load_adapter()
    monkeypatch.setattr(adapter, "_workspace_root", lambda: tmp_path)
    raw = adapter.build_output({"hook_event_name": "PreCompact"}, "pre_compact_context")
    assert raw is not None
    assert "state.md" in raw


def test_claude_settings_declare_pre_compact() -> None:
    hooks = json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))["hooks"]
    assert "PreCompact" in hooks
    group = hooks["PreCompact"][0]
    assert group.get("matcher") == "auto|manual"
    assert group["hooks"][0]["type"] == "command"
