#!/usr/bin/env python3
"""session_turnover_gate.py - Stop hook for real session-turnover invariants.

Verifies the fast quality gate (secrets + strict wiring), state.md/git drift and
unpushed commits. Emits a harness-readable verdict on stdout instead of only
writing warnings to stderr (which some harnesses discard).

Contract: reads JSON on stdin; writes JSON on stdout:
  - ``{"decision": "block", "reason": ...}`` when secrets/wiring fail (unless the
    turn was already continued by a Stop hook, i.e. ``stop_hook_active``);
  - ``{"injectSteps": [{"systemMessage": ...}]}`` for drift/dirty/unpushed;
  - ``{}`` when everything is clean.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

from corporate_engineer.quality.gate import QualityGateRunner

_MAX_MESSAGE = 400


def get_workspace_root() -> Path:
    """Resolve repository workspace root from cwd or script location."""
    current = Path.cwd().resolve()
    if current.name == ".agents":
        return current.parent
    for parent in [current] + list(current.parents):
        if (parent / "state.md").exists() or (parent / ".git").exists():
            return parent
    return current


def _run_fast_quality_gate(root: Path) -> list[str]:
    """Run the fast quality checks (IMP-0052 / ADR-044) returning human-readable failures.

    Never raises: any error (including cancellation/timeout, CHAOS-001) degrades to a
    descriptive failure entry so the agent loop can always terminate cleanly.
    """
    failures: list[str] = []
    try:
        runner = QualityGateRunner(project_root=root)
        secret_res = runner.run_secret_scan()
        if not secret_res.get("passed", False):
            count = len(secret_res.get("findings", []))
            failures.append(f"secret_scan reprovado ({count} achado(s))")
        wiring_res = runner.run_wiring_audit(strict_reachability=True)
        if not wiring_res.get("passed", False):
            failures.append("wiring/reachability reprovado")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"quality gate indisponível ({type(exc).__name__}: {exc})")
    return failures


def _state_md_branch(root: Path) -> str:
    """Extract the branch recorded in state.md (empty when unavailable)."""
    try:
        for line in (root / "state.md").read_text(encoding="utf-8", errors="ignore").splitlines():
            if "**Branch Ativa**" in line:
                match = re.search(r"`([^`]+)`", line)
                if match:
                    return match.group(1)
    except OSError:
        pass
    return ""


def _run_git(root: Path, args: list[str]) -> subprocess.CompletedProcess[str] | None:
    try:
        return subprocess.run(
            ["git", *args],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(root),
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _collect_git_signals(root: Path) -> dict[str, Any]:
    """Collect active branch, dirty count and unpushed count without raising."""
    signals: dict[str, Any] = {
        "dirty_count": 0,
        "state_branch": _state_md_branch(root),
        "active_branch": "",
        "unpushed_count": 0,
    }

    branch_proc = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if branch_proc is not None and branch_proc.returncode == 0:
        signals["active_branch"] = branch_proc.stdout.strip()

    status_proc = _run_git(root, ["status", "--porcelain"])
    if status_proc is not None and status_proc.returncode == 0:
        signals["dirty_count"] = len(
            [line for line in status_proc.stdout.splitlines() if line.strip()]
        )

    ahead_proc = _run_git(root, ["rev-list", "--count", "@{u}..HEAD"])
    if ahead_proc is not None and ahead_proc.returncode == 0:
        try:
            signals["unpushed_count"] = int(ahead_proc.stdout.strip() or 0)
        except ValueError:
            signals["unpushed_count"] = 0
    return signals


def build_turnover_verdict(
    *,
    quality_failures: list[str],
    dirty_count: int,
    state_branch: str,
    active_branch: str,
    unpushed_count: int,
    stop_hook_active: bool,
) -> dict[str, Any]:
    """Pure verdict builder (unit-testable): block on quality, warn on drift."""
    warnings: list[str] = []
    if state_branch and active_branch and state_branch != active_branch:
        warnings.append(f"state.md aponta '{state_branch}' mas HEAD esta em '{active_branch}'")
    if dirty_count:
        warnings.append(f"{dirty_count} arquivo(s) modificado(s) sem commit")
    if unpushed_count:
        warnings.append(f"{unpushed_count} commit(s) sem push")

    if quality_failures:
        reason = "Quality gate reprovado no Stop: " + "; ".join(quality_failures)
        if stop_hook_active:
            message = f"{reason} (ja continuado por Stop; nao bloqueia de novo)"
            return {"injectSteps": [{"systemMessage": {"systemMessage": message[:_MAX_MESSAGE]}}]}
        return {"decision": "block", "reason": reason[:_MAX_MESSAGE]}

    if warnings:
        message = (
            "[TURNOVER GATE] "
            + " | ".join(warnings)
            + ". Atualize state.md e rode /preflight antes de concluir."
        )
        return {"injectSteps": [{"systemMessage": {"systemMessage": message[:_MAX_MESSAGE]}}]}
    return {}


def _read_payload() -> dict[str, Any]:
    try:
        if sys.stdin.isatty():
            return {}
        content = sys.stdin.read()
        parsed = json.loads(content) if content.strip() else {}
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, OSError):
        return {}


def _run_contract_gate(root: Path) -> list[str]:
    """Enforce executable governance contracts at Stop (IMP-0065); never raises."""
    try:
        from corporate_engineer.quality.contract_enforcer import ContractEnforcer

        report = ContractEnforcer(workspace_root=root).audit(scope="stop")
        return [
            f"contract {violation.contract_id}: {violation.detail}"
            for violation in report.violations
            if violation.severity.value == "BLOCK"
        ]
    except Exception as exc:  # noqa: BLE001
        return [f"contract gate indisponível ({type(exc).__name__}: {exc})"]


def run_session_turnover_gate_hook() -> None:
    payload = _read_payload()
    root = get_workspace_root()
    verdict = build_turnover_verdict(
        quality_failures=_run_fast_quality_gate(root) + _run_contract_gate(root),
        stop_hook_active=bool(payload.get("stop_hook_active")),
        **_collect_git_signals(root),
    )

    reason = verdict.get("reason")
    if isinstance(reason, str) and reason:
        sys.stderr.write(f"\n[CORP-PIPELINE / STOP] {reason}\n")
    for step in verdict.get("injectSteps", []):
        message = step.get("systemMessage", {}).get("systemMessage")
        if isinstance(message, str) and message:
            sys.stderr.write(f"\n[CORP-PIPELINE / STOP] {message}\n")

    sys.stdout.write(json.dumps(verdict, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    run_session_turnover_gate_hook()
