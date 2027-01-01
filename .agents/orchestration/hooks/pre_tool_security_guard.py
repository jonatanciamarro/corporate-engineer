#!/usr/bin/env python3
"""
pre_tool_security_guard.py - Antigravity PreToolUse Hook for Zero-Secret Guard.
Executes before write_file or edit_file to block credentials from ever reaching disk.
Contract: Reads JSON on stdin, outputs valid protojson decision on stdout.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def get_workspace_root() -> Path:
    """Resolve repository workspace root from cwd or script location."""
    current = Path.cwd().resolve()
    if current.name == ".agents":
        return current.parent
    for parent in [current] + list(current.parents):
        if (parent / "state.md").exists() or (parent / ".git").exists():
            return parent
    return current


def _fallback_decision(reason: str) -> dict:
    """Fail closed on guard errors, preserving the documented escape hatch."""
    if os.environ.get("CORP_HOOK_FAIL_OPEN") == "1":
        return {
            "decision": "allow",
            "reason": f"Fail-open override (CORP_HOOK_FAIL_OPEN=1): {reason}",
        }
    return {
        "decision": "deny",
        "reason": f"Fail-closed PreToolUse guard: {reason}",
    }


_REMEDIATION_HINT = (
    "Remediation: in the repo root run `uv python install 3.11.9` and "
    '`uv pip install -e ".[dev,onnx]"` (or activate the project .venv).'
)


def _internal_error_reason(exc: Exception) -> str:
    """Compose the fail-closed reason with the exact remediation (IMP-0101)."""
    return f"internal error: {exc}. {_REMEDIATION_HINT}"


def run_pre_tool_security_guard_hook() -> None:
    raw_input_data: dict = {}
    payload_error = ""
    try:
        if not sys.stdin.isatty():
            content = sys.stdin.read()
            if content.strip():
                parsed = json.loads(content)
                raw_input_data = parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError as exc:
        payload_error = f"malformed JSON payload: {exc}"
    except OSError as exc:
        payload_error = f"stdin read error: {exc}"

    root = get_workspace_root()
    src_dir = str(root / "src")
    if src_dir not in sys.path:
        sys.path.insert(0, src_dir)

    if payload_error:
        decision = _fallback_decision(payload_error)
    else:
        try:
            from corporate_engineer.quality.tool_security_guard import evaluate_tool_security

            decision = evaluate_tool_security(raw_input_data, workspace_root=root)
        except Exception as e:  # noqa: BLE001
            decision = _fallback_decision(_internal_error_reason(e))

    sys.stdout.write(json.dumps(decision, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    run_pre_tool_security_guard_hook()
