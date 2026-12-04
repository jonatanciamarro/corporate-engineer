#!/usr/bin/env python3
"""
session_turnover_gate.py - Antigravity Stop Hook for Session Turnover Invariants.
Executes when the agent loop terminates, verifying state.md synchronization
and alerting about any pending pre-flight checks or unpushed branches.
Contract: Reads JSON on stdin, outputs empty JSON object {} on stdout.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from corporate_engineer.quality.gate import QualityGateRunner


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
        wiring_res = runner.run_wiring_audit(strict_reachability=False)
        if not wiring_res.get("passed", False):
            failures.append("wiring/reachability reprovado")
    except Exception as exc:  # noqa: BLE001
        failures.append(f"quality gate indisponível ({type(exc).__name__}: {exc})")
    return failures


def run_session_turnover_gate_hook() -> None:
    root = get_workspace_root()

    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(root),
        )
        if proc.returncode == 0 and proc.stdout.strip():
            modified_count = len(proc.stdout.splitlines())
            sys.stderr.write(
                f"\n⚠️ [TURNOVER GATE]: {modified_count} arquivo(s) modificado(s) ou não commitado(s). "
                "Lembre-se de atualizar o `state.md` e executar `/preflight` antes de concluir.\n"
            )
    except Exception:  # noqa: BLE001
        pass

    for failure in _run_fast_quality_gate(root):
        sys.stderr.write(f"\n⚠️ [TURNOVER GATE]: Quality gate reprovado: {failure}.\n")

    sys.stdout.write(json.dumps({}, ensure_ascii=False))
    sys.stdout.flush()


if __name__ == "__main__":
    run_session_turnover_gate_hook()
