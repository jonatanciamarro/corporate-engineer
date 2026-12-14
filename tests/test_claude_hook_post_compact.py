"""Shift-Left TDD for IMP-0082 follow-up: PostCompact re-injects context.

Depois de uma compactacao o resumo pode ter descartado o contexto derivado do
`state.md`. O `PostCompact` roda o hook `session_start` de novo (contexto
re-injetado no proximo prompt), tanto no Claude Code (settings) quanto no
plugin OpenCode, onde o evento real correspondente e `session.compaction.ended`.
"""

from __future__ import annotations

import json
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
CLAUDE_SETTINGS_PATH = WORKSPACE_ROOT / ".claude" / "settings.json"
PLUGIN_PATH = WORKSPACE_ROOT / ".opencode" / "plugins" / "corp-pipeline" / "index.js"


def test_claude_settings_declare_post_compact_reinjecting_session_start() -> None:
    hooks = json.loads(CLAUDE_SETTINGS_PATH.read_text(encoding="utf-8"))["hooks"]
    assert "PostCompact" in hooks
    group = hooks["PostCompact"][0]
    assert group.get("matcher") == "auto|manual"
    commands = [handler["command"] for handler in group["hooks"]]
    assert commands
    assert all("harness_hook.py session_start" in command for command in commands)


def test_opencode_plugin_reinjects_context_after_compaction() -> None:
    text = PLUGIN_PATH.read_text(encoding="utf-8")
    marker = text.find("session.compaction.ended")
    assert marker != -1, "plugin nao assina session.compaction.ended"
    window = text[marker : marker + 800]
    assert 'dispatch(root, "session_start"' in window, (
        "assinatura de compactacao sem re-dispatch do session_start"
    )


def test_opencode_plugin_aborts_compaction_subscription_on_cleanup() -> None:
    text = PLUGIN_PATH.read_text(encoding="utf-8")
    assert "compactController" in text
    cleanup = text[text.rfind("return () =>") :]
    assert "compactController.abort()" in cleanup
