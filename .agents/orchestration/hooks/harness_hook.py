#!/usr/bin/env python3
"""harness_hook.py - Universal Corp-Pipeline hook adapter for Claude Code and Codex.

Both harnesses speak the same hook dialect: JSON on stdin with `hook_event_name`,
`tool_name`/`tool_input`, `prompt` and `cwd`; JSON on stdout with
`hookSpecificOutput.{additionalContext,permissionDecision}`.

The Corp-Pipeline hooks were written for the Antigravity contract
(`toolCall.name/args` + protojson `injectSteps`), so this adapter translates in
both directions. It is stdlib-only: `run_hook.py` forwards to the workspace venv.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

_TOOL_NAME_MAP = {
    "write": "write_file",
    "edit": "edit_file",
    "multiedit": "edit_file",
    "notebookedit": "edit_file",
    "apply_patch": "edit_file",
    "bash": "bash",
    "powershell": "bash",
    "shell": "bash",
}

_PATCH_PATH_RE = re.compile(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", re.MULTILINE)

_CONTEXT_EVENTS = frozenset(
    {"SessionStart", "UserPromptSubmit", "PostToolUse", "PostToolUseFailure"}
)

# IMP-0082 Onda 2 / ADR-067: common input fields forwarded verbatim so the
# Corp-Pipeline hooks can use them (session/mode/tool/agent provenance).
_FORWARDED_FIELDS = (
    "session_id",
    "permission_mode",
    "tool_use_id",
    "agent_id",
    "agent_type",
    "source",
    "last_assistant_message",
)

# IMP-0082 / ADR-067: timeout ordering is harness > adapter > child. The
# adapter must finish (and print a verdict) before the harness kills it, and
# must stop waiting on the child before its own budget expires.
HARNESS_HOOK_TIMEOUT_SECONDS = 45.0
CHILD_HOOK_TIMEOUT_SECONDS = 30.0


def _child_env() -> dict[str, str]:
    """Child environment pinning run_hook's own forward timeout below ours."""
    return {
        **os.environ,
        "CORP_HOOK_TIMEOUT_SECONDS": str(int(CHILD_HOOK_TIMEOUT_SECONDS)),
    }


def _workspace_root() -> Path:
    """Resolve repo root from .agents/orchestration/hooks/harness_hook.py."""
    return Path(__file__).resolve().parents[3]


def _extract_patch_path(command: str) -> str:
    match = _PATCH_PATH_RE.search(command)
    return match.group(1).strip() if match else ""


def _extract_edit_text(args_in: dict[str, Any]) -> tuple[Any, Any]:
    """Content/replacement for write/edit-style tools (incl. MultiEdit edits[])."""
    content = args_in.get("content")
    if content is None:
        content = args_in.get("new_source")
    replacement = args_in.get("new_string")
    if replacement is None:
        replacement = args_in.get("new_source")
    edits = args_in.get("edits")
    if isinstance(edits, list):
        edit_parts = [
            str(edit.get("new_string") or edit.get("content") or "")
            for edit in edits
            if isinstance(edit, dict)
        ]
        edit_text = "\n".join(part for part in edit_parts if part)
        if edit_text:
            content = edit_text if content is None else content
            replacement = edit_text if replacement is None else replacement
    if replacement is None:
        replacement = content
    return content, replacement


def normalize_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Translate a Claude Code / Codex hook event into the Corp-Pipeline contract."""
    raw_tool = str(payload.get("tool_name") or "")
    tool_input = payload.get("tool_input")
    args_in = tool_input if isinstance(tool_input, dict) else {}

    command = str(args_in.get("command") or "")
    path = str(
        args_in.get("file_path") or args_in.get("path") or args_in.get("notebook_path") or ""
    )
    if not path and raw_tool.lower() == "apply_patch":
        path = _extract_patch_path(command)

    content, replacement = _extract_edit_text(args_in)

    normalized: dict[str, Any] = {
        "toolCall": {
            "name": _TOOL_NAME_MAP.get(raw_tool.lower(), raw_tool),
            "args": {
                "Path": path,
                "Content": content if content is not None else "",
                "Replacement": replacement if replacement is not None else "",
                "CommandLine": command,
            },
        },
        "invocationNum": 1,
        # Forwarded so the Stop gate can avoid blocking twice in a row
        # (the harness sets it when the turn already continued).
        "stop_hook_active": bool(payload.get("stop_hook_active")),
    }
    for field in _FORWARDED_FIELDS:
        value = payload.get(field)
        if value is not None:
            normalized[field] = value

    prompt = payload.get("prompt")
    if isinstance(prompt, str):
        normalized["text"] = prompt
        normalized["lastUserInput"] = prompt
    cwd = payload.get("cwd")
    if isinstance(cwd, str) and cwd:
        normalized["workspacePaths"] = [cwd]
    return normalized


def extract_messages(result: Any) -> str:
    """Flatten protojson injectSteps[].systemMessage.systemMessage into plain text."""
    if not isinstance(result, dict):
        return ""
    steps = result.get("injectSteps")
    if not isinstance(steps, list):
        return ""
    messages: list[str] = []
    for step in steps:
        if not isinstance(step, dict):
            continue
        system_message = step.get("systemMessage")
        if isinstance(system_message, dict):
            message = system_message.get("systemMessage")
            if isinstance(message, str) and message.strip():
                messages.append(message.strip())
    return "\n".join(messages)


def _format_pre_tool_use(decision: str, result: dict[str, Any], message: str) -> str | None:
    """PreToolUse JSON: deny/ask only -- `allow` is never forwarded.

    Forwarding `allow` would skip the user's permission prompt for every
    tool the guard merely doesn't block; silence keeps the normal flow.
    """
    if decision in {"deny", "block"}:
        permission = "deny"
    elif decision == "ask":
        permission = "ask"
    else:
        return None
    reason = str(result.get("reason") or "Bloqueado pelo Corp-Pipeline.")
    payload: dict[str, Any] = {
        "hookEventName": "PreToolUse",
        "permissionDecision": permission,
        "permissionDecisionReason": reason,
    }
    if message:
        payload["additionalContext"] = message
    return json.dumps({"hookSpecificOutput": payload}, ensure_ascii=False)


def _format_permission_request(decision: str, result: dict[str, Any]) -> str | None:
    """PermissionRequest JSON: only a guard deny becomes an explicit denial."""
    if decision not in {"deny", "block"}:
        return None
    reason = str(result.get("reason") or "Bloqueado pelo Corp-Pipeline.")
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {"behavior": "deny", "message": reason},
            }
        },
        ensure_ascii=False,
    )


# Allowlisted by the harness: OSC 0/1/2/9/99/777 or a bare BEL. A desktop
# bell is the portable subset and needs no terminal-specific escape.
_NOTIFICATION_SEQUENCE = "\u0007"


def _format_notification() -> str:
    """Notification is display-only: ring the terminal bell, no pipeline hook."""
    return json.dumps({"terminalSequence": _NOTIFICATION_SEQUENCE})


def _format_pre_compact() -> str:
    """Compaction instructions (plain-text stdout) preserving the pipeline state.

    The harness feeds this stdout to the compaction summary, so the current
    branch recorded in ``state.md`` survives context compaction. Local-only:
    no Corp-Pipeline hook is dispatched, and failures never break compaction.
    """
    branch = ""
    try:
        text = (_workspace_root() / "state.md").read_text(encoding="utf-8", errors="ignore")
        for line in text.splitlines():
            if "Branch Ativa" in line:
                branch = " ".join(line.split())[:200]
                break
    except OSError:
        branch = ""
    reminder = (
        "Preserve the Corp-Pipeline project state in this summary: the current "
        "branch and active wave from state.md, pending pre-flight gates, and any "
        "uncommitted work in progress."
    )
    return f"{reminder}\nstate.md: {branch}" if branch else reminder


def format_output(event_name: str, hook_result: Any) -> str | None:
    """Render a Corp-Pipeline hook result as the harness JSON contract."""
    if event_name == "Notification":
        return _format_notification()
    result = hook_result if isinstance(hook_result, dict) else {}
    message = extract_messages(result)
    decision = str(result.get("decision") or result.get("permissionDecision") or "").lower()

    if event_name == "PreToolUse":
        return _format_pre_tool_use(decision, result, message)

    if event_name == "PermissionRequest":
        return _format_permission_request(decision, result)

    if event_name in {"Stop", "SubagentStop"}:
        if decision in {"deny", "block"}:
            reason = str(result.get("reason") or message or "Corp-Pipeline Stop gate blocked.")
            return json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False)
        if message:
            # Non-error feedback: additionalContext keeps the conversation going
            # without forcing a hard "don't stop" (avoids the block loop).
            return json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": event_name,
                        "additionalContext": message,
                    }
                },
                ensure_ascii=False,
            )
        return None

    if not message:
        return None
    if event_name in _CONTEXT_EVENTS:
        return json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": event_name,
                    "additionalContext": message,
                }
            },
            ensure_ascii=False,
        )
    return None


def run_pipeline_hook(hook_name: str, payload: dict[str, Any]) -> Any:
    """Dispatch to the canonical run_hook.py launcher and parse its protojson.

    Returns ``None`` when the hook could not produce a trustworthy answer
    (spawn error, timeout or malformed JSON); callers fail closed on that.
    """
    runner = _workspace_root() / ".agents" / "orchestration" / "hooks" / "run_hook.py"
    try:
        completed = subprocess.run(
            [sys.executable, str(runner), hook_name],
            input=json.dumps(payload, ensure_ascii=False),
            text=True,
            capture_output=True,
            cwd=str(runner.parent),
            timeout=HARNESS_HOOK_TIMEOUT_SECONDS,
            check=False,
            env=_child_env(),
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    stdout = completed.stdout.strip()
    if not stdout:
        return {}
    try:
        return json.loads(stdout)
    except json.JSONDecodeError:
        return None


def failure_output(event_name: str) -> str | None:
    """Fail closed on PreToolUse unless CORP_HOOK_FAIL_OPEN=1 is set."""
    if event_name != "PreToolUse" or os.environ.get("CORP_HOOK_FAIL_OPEN") == "1":
        return None
    return json.dumps(
        {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    "Corp-Pipeline hook failed closed (set CORP_HOOK_FAIL_OPEN=1 to bypass)."
                ),
            }
        },
        ensure_ascii=False,
    )


def build_output(payload: dict[str, Any], hook_name: str) -> str | None:
    """Run a hook for one harness event and render its output."""
    event_name = str(payload.get("hook_event_name") or "")
    if event_name == "Notification":
        # Display-only event: no Corp-Pipeline hook is dispatched.
        return format_output(event_name, {})
    if event_name == "PreCompact":
        # Compaction instructions are plain-text stdout, built locally.
        return _format_pre_compact()
    result = run_pipeline_hook(hook_name, normalize_payload(payload))
    if result is None:
        return failure_output(event_name)
    return format_output(event_name, result)


def main(argv: list[str]) -> int:
    hook_name = argv[1] if len(argv) > 1 else ""
    if not hook_name:
        sys.stderr.write("usage: harness_hook.py <hook_name>\n")
        return 1

    try:
        raw = sys.stdin.read()
        payload = json.loads(raw) if raw.strip() else {}
    except (json.JSONDecodeError, OSError):
        payload = {}
    if not isinstance(payload, dict):
        payload = {}

    output = build_output(payload, hook_name)
    if output:
        sys.stdout.write(output)
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
