"""
Environment Doctor & Safe-Scope Auto-Remediation Engine (IMP-0048 / ADR-041).
Implements closed-loop Probe -> Safe-Scope Remediate -> Re-Verify -> Circuit Breaker
so missing local dependencies (e.g., Windows MSVC runtime DLLs inside .venv) are
detected and fixed cleanly without silent fallbacks or unauthorized system mutations.
"""

from __future__ import annotations

import importlib
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from corporate_engineer.models import (
    DoctorCheckResult,
    DoctorCheckStatus,
    EnvironmentDoctorReport,
    RemediationScope,
)
from corporate_engineer.telemetry.fallback import (
    emit_fallback_event,
    register_windows_dll_directories,
)

_CACHE_LOCK = threading.RLock()
_DOCTOR_CACHE: dict[tuple[str, str], EnvironmentDoctorReport] = {}


def _default_node_candidates() -> list[Path]:
    """Well-known Node.js install locations (PATH is not always inherited)."""
    candidates: list[Path] = []
    if os.name == "nt":
        program_files = os.environ.get("ProgramFiles")
        if program_files:
            candidates.append(Path(program_files) / "nodejs" / "node.exe")
        local_appdata = os.environ.get("LOCALAPPDATA")
        if local_appdata:
            candidates.append(Path(local_appdata) / "Programs" / "nodejs" / "node.exe")
        program_files_x86 = os.environ.get("ProgramFiles(x86)")
        if program_files_x86:
            candidates.append(Path(program_files_x86) / "nodejs" / "node.exe")
    else:
        candidates.extend((Path("/usr/local/bin/node"), Path("/usr/bin/node")))
    return candidates


def _resolve_node_binary(candidates: Sequence[Path] | None = None) -> str | None:
    """Resolve node from PATH, falling back to known install locations."""
    found = shutil.which("node")
    if found:
        return found
    for candidate in _default_node_candidates() if candidates is None else candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def clear_doctor_cache() -> None:
    """Clear the process-wide cached EnvironmentDoctor report."""
    with _CACHE_LOCK:
        _DOCTOR_CACHE.clear()


def _default_pip_installer(packages: list[str]) -> tuple[bool, str]:
    """Install packages strictly inside the active Python environment (.venv)."""
    try:
        proc = subprocess.run(
            [sys.executable, "-m", "pip", "install", "--quiet", *packages],
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"{type(exc).__name__}: {exc}"

    if proc.returncode == 0:
        return True, (proc.stdout or "pip install succeeded").strip()
    detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
    return False, detail


class EnvironmentDoctor:
    """Closed-loop environment probe and safe-scope auto-remediator."""

    def __init__(
        self,
        workspace_root: str | Path = ".",
        *,
        pip_installer: Callable[[list[str]], tuple[bool, str]] | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self._pip_installer = pip_installer or _default_pip_installer

    @staticmethod
    def _probe_onnx_import() -> tuple[bool, str]:
        """Register safe DLL directories and test importing onnxruntime."""
        register_windows_dll_directories()
        try:
            importlib.invalidate_caches()
            ort = importlib.import_module("onnxruntime")
            version = getattr(ort, "__version__", "unknown")
            return True, f"onnxruntime {version} loaded"
        except (ImportError, RuntimeError, AttributeError, OSError) as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def _check_venv_python(self) -> DoctorCheckResult:
        candidates = (
            self.workspace_root / ".venv" / "Scripts" / "python.exe",
            self.workspace_root / ".venv" / "bin" / "python",
        )
        for candidate in candidates:
            if candidate.is_file():
                return DoctorCheckResult(
                    check_id="venv_python",
                    name="Workspace Virtualenv (.venv)",
                    status=DoctorCheckStatus.PASS,
                    scope=RemediationScope.SAFE_LOCAL,
                    detail=f"Found {candidate}",
                )
        return DoctorCheckResult(
            check_id="venv_python",
            name="Workspace Virtualenv (.venv)",
            status=DoctorCheckStatus.WARN,
            scope=RemediationScope.SYSTEM_MUTATION,
            detail="No .venv found in workspace root; using active interpreter",
            remediation_action="python -m venv .venv",
        )

    def _check_onnx_runtime(self, *, fix: bool) -> DoctorCheckResult:
        ok, detail = self._probe_onnx_import()
        if ok:
            return DoctorCheckResult(
                check_id="onnx_runtime",
                name="ONNX Runtime & MSVC DLLs",
                status=DoctorCheckStatus.PASS,
                scope=RemediationScope.SAFE_LOCAL,
                detail=detail,
            )

        if not fix:
            return DoctorCheckResult(
                check_id="onnx_runtime",
                name="ONNX Runtime & MSVC DLLs",
                status=DoctorCheckStatus.WARN,
                scope=RemediationScope.SAFE_LOCAL,
                detail=detail,
                remediation_action="corporate-engineer doctor --fix (installs msvc-runtime in .venv)",
            )

        # SAFE_LOCAL auto-remediation: install msvc-runtime in .venv and re-verify
        try:
            install_ok, install_msg = self._pip_installer(["msvc-runtime"])
        except Exception as exc:  # noqa: BLE001
            install_ok, install_msg = False, f"{type(exc).__name__}: {exc}"

        if install_ok:
            re_ok, re_detail = self._probe_onnx_import()
            if re_ok:
                return DoctorCheckResult(
                    check_id="onnx_runtime",
                    name="ONNX Runtime & MSVC DLLs",
                    status=DoctorCheckStatus.FIXED,
                    scope=RemediationScope.SAFE_LOCAL,
                    auto_remediated=True,
                    detail=f"Auto-remediated via msvc-runtime in .venv ({re_detail})",
                )
            detail = f"After msvc-runtime install: {re_detail}"
        else:
            detail = f"{detail} | pip msvc-runtime failed: {install_msg}"

        system_action = "winget install Microsoft.VCRedist.2015+.x64"
        emit_fallback_event(
            component="quality.doctor",
            primary="onnxruntime",
            fallback="heuristic-fallback",
            reason=detail,
            action_required=system_action,
        )
        return DoctorCheckResult(
            check_id="onnx_runtime",
            name="ONNX Runtime & MSVC DLLs",
            status=DoctorCheckStatus.FAIL,
            scope=RemediationScope.SYSTEM_MUTATION,
            auto_remediated=False,
            detail=detail,
            remediation_action=system_action,
        )

    def _check_onnx_artifacts(self) -> DoctorCheckResult:
        models_dir = self.workspace_root / "models"
        nli_int8 = models_dir / "model_int8.onnx"
        causal_onnx = models_dir / "model.onnx"
        tokenizer = models_dir / "tokenizer.json"

        if nli_int8.is_file() and tokenizer.is_file():
            return DoctorCheckResult(
                check_id="onnx_artifacts",
                name="System-One ONNX Artifacts",
                status=DoctorCheckStatus.PASS,
                scope=RemediationScope.SAFE_LOCAL,
                detail="Calibrated NLI artifact models/model_int8.onnx + tokenizer.json ready",
            )
        if causal_onnx.is_file() and tokenizer.is_file():
            return DoctorCheckResult(
                check_id="onnx_artifacts",
                name="System-One ONNX Artifacts",
                status=DoctorCheckStatus.WARN,
                scope=RemediationScope.SYSTEM_MUTATION,
                detail=(
                    "models/model.onnx (CausalLM vocab head) + tokenizer.json present, "
                    "but calibrated NLI head models/model_int8.onnx is absent"
                ),
                remediation_action="Export calibrated NLI head to models/model_int8.onnx",
            )
        return DoctorCheckResult(
            check_id="onnx_artifacts",
            name="System-One ONNX Artifacts",
            status=DoctorCheckStatus.WARN,
            scope=RemediationScope.SYSTEM_MUTATION,
            detail="Missing ONNX model_int8.onnx/model.onnx or tokenizer.json in models/",
            remediation_action="Run System-One ONNX export to populate models/model_int8.onnx",
        )

    def _check_mcp_wrapper(self) -> DoctorCheckResult:
        plugin_dir = self.workspace_root / ".agents" / "plugins" / "corporate-engineer"
        mjs = plugin_dir / "launch_mcp.mjs"
        py_launcher = plugin_dir / "launch_mcp.py"
        cfg = plugin_dir / "mcp_config.json"
        node_bin = _resolve_node_binary()

        missing = [p.name for p in (mjs, py_launcher, cfg) if not p.is_file()]
        if node_bin and not missing:
            return DoctorCheckResult(
                check_id="mcp_wrapper",
                name="Cross-Platform MCP Wrapper",
                status=DoctorCheckStatus.PASS,
                scope=RemediationScope.SAFE_LOCAL,
                detail=f"node ({node_bin}) + launch_mcp.mjs ready",
            )
        detail = (
            "node binary not found on PATH"
            if not node_bin
            else f"Missing MCP plugin files: {', '.join(missing)}"
        )
        return DoctorCheckResult(
            check_id="mcp_wrapper",
            name="Cross-Platform MCP Wrapper",
            status=DoctorCheckStatus.WARN,
            scope=RemediationScope.SYSTEM_MUTATION,
            detail=detail,
            remediation_action="Ensure Node.js is installed and plugin launcher files exist",
        )

    def _check_hooks_priority(self) -> DoctorCheckResult:
        hooks_json = self.workspace_root / ".agents" / "hooks.json"
        run_hook = self.workspace_root / ".agents" / "orchestration" / "hooks" / "run_hook.py"
        if not hooks_json.is_file() or not run_hook.is_file():
            return DoctorCheckResult(
                check_id="hooks_priority",
                name="Lifecycle Hooks (.venv Priority)",
                status=DoctorCheckStatus.WARN,
                scope=RemediationScope.SAFE_LOCAL,
                detail="Missing .agents/hooks.json or run_hook.py in workspace",
            )
        try:
            raw = json.loads(hooks_json.read_text(encoding="utf-8"))
            cmd = raw["corp-pipeline-orchestrator"]["SessionStart"][0]["command"]
            if ".venv" in cmd:
                return DoctorCheckResult(
                    check_id="hooks_priority",
                    name="Lifecycle Hooks (.venv Priority)",
                    status=DoctorCheckStatus.PASS,
                    scope=RemediationScope.SAFE_LOCAL,
                    detail="hooks.json prioritizes .venv Python before global fallbacks",
                )
        except (OSError, KeyError, IndexError, TypeError, json.JSONDecodeError) as exc:
            return DoctorCheckResult(
                check_id="hooks_priority",
                name="Lifecycle Hooks (.venv Priority)",
                status=DoctorCheckStatus.WARN,
                scope=RemediationScope.SAFE_LOCAL,
                detail=f"Unable to parse hooks.json: {exc}",
            )
        return DoctorCheckResult(
            check_id="hooks_priority",
            name="Lifecycle Hooks (.venv Priority)",
            status=DoctorCheckStatus.WARN,
            scope=RemediationScope.SAFE_LOCAL,
            detail="hooks.json does not prioritize .venv Python",
            remediation_action="Prepend .venv Python in .agents/hooks.json commands",
        )

    def run(self, *, fix: bool = False, use_cache: bool = True) -> EnvironmentDoctorReport:
        """Execute closed-loop environment diagnostics and optional SAFE_LOCAL remediation."""
        cache_key = (str(self.workspace_root), sys.executable)
        if use_cache and not fix:
            with _CACHE_LOCK:
                cached = _DOCTOR_CACHE.get(cache_key)
                if cached is not None:
                    return cached

        start = time.perf_counter()
        checks = [
            self._check_venv_python(),
            self._check_onnx_runtime(fix=fix),
            self._check_onnx_artifacts(),
            self._check_mcp_wrapper(),
            self._check_hooks_priority(),
        ]

        auto_fixed_count = sum(1 for c in checks if c.auto_remediated)
        pending_safe: list[str] = []
        pending_system: list[str] = []
        has_fail = False

        for c in checks:
            if c.status == DoctorCheckStatus.FAIL:
                has_fail = True
            if (
                c.status in (DoctorCheckStatus.WARN, DoctorCheckStatus.FAIL)
                and c.remediation_action
            ):
                entry = f"[{c.check_id}] {c.remediation_action}"
                if c.scope == RemediationScope.SAFE_LOCAL:
                    pending_safe.append(entry)
                else:
                    pending_system.append(entry)

        if has_fail:
            overall = "DEGRADED"
        elif auto_fixed_count > 0:
            overall = "REMEDIATED"
        else:
            overall = "HEALTHY"

        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        report = EnvironmentDoctorReport(
            workspace_root=str(self.workspace_root),
            overall_status=overall,
            checks=checks,
            auto_fixed_count=auto_fixed_count,
            pending_safe_fixes=pending_safe,
            pending_system_mutations=pending_system,
            duration_ms=duration_ms,
        )

        if not fix:
            with _CACHE_LOCK:
                _DOCTOR_CACHE[cache_key] = report
        else:
            with _CACHE_LOCK:
                _DOCTOR_CACHE.pop(cache_key, None)

        return report

    @staticmethod
    def format_compact_tag(report: EnvironmentDoctorReport) -> str:
        """Return a concise single-token status tag for PreInvocation hooks."""
        if report.auto_fixed_count > 0:
            return f"ENV:FIXED({report.auto_fixed_count})"
        if report.pending_safe_fixes:
            return f"ENV:FIXABLE({len(report.pending_safe_fixes)})"
        if report.overall_status == "DEGRADED":
            return "ENV:DEGRADED"
        return "ENV:OK"

    @staticmethod
    def format_markdown(report: EnvironmentDoctorReport) -> str:
        """Render a readable Markdown diagnostic and remediation report."""
        lines = [
            f"# Environment Doctor (`{report.overall_status}`)",
            f"- **Workspace**: `{report.workspace_root}`",
            f"- **Auto-Fixed**: `{report.auto_fixed_count}` | **Duration**: `{report.duration_ms} ms`",
            "",
            "| Check | Status | Scope | Detail |",
            "|---|---|---|---|",
        ]
        for c in report.checks:
            lines.append(
                f"| `{c.check_id}` | `{c.status.value}` | `{c.scope.value}` | {c.detail} |"
            )
        if report.pending_safe_fixes:
            lines.extend(["", "## Pending Safe Fixes (`SAFE_LOCAL`)"])
            lines.extend(f"- {item}" for item in report.pending_safe_fixes)
        if report.pending_system_mutations:
            lines.extend(["", "## Pending System Actions (`SYSTEM_MUTATION`)"])
            lines.extend(f"- {item}" for item in report.pending_system_mutations)
        return "\n".join(lines)
